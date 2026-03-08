"""
classifier.py
Calls either the HuggingFace Inference API or a local Ollama server to assign
a drug family name to each pharmaceutical item name.
"""

import json
import os
import re

import tenacity

import config

# Lazy-initialised clients
_hf_client = None
_ollama_client = None


def _get_hf_client():
    global _hf_client
    if _hf_client is None:
        from huggingface_hub import InferenceClient
        token = os.environ.get("HF_TOKEN")
        if not token:
            raise EnvironmentError("HF_TOKEN environment variable is not set.")
        _hf_client = InferenceClient(model=config.HF_MODEL_ID, token=token)
    return _hf_client


def _get_ollama_client():
    global _ollama_client
    if _ollama_client is None:
        from openai import OpenAI
        _ollama_client = OpenAI(base_url=config.OLLAMA_BASE_URL, api_key="ollama")
    return _ollama_client


SYSTEM_PROMPT = (
    "You are a pharmaceutical reference data engineer. "
    "Your task is: given a reference standard or impurity item name, identify the single parent Active Pharmaceutical "
    "Ingredient (API) that the item is derived from, related to, or a variant of. "
    "Return ONLY a JSON object mapping each bracket number to that parent API name.\n\n"
    "Rules:\n"
    "- The answer is always a specific single drug name like 'Warfarin', 'Metformin', 'Atorvastatin' — "
    "never a drug class like 'Statins', 'Biguanides', or 'Anticoagulants'.\n"
    "- Ignore salt forms (Hydrochloride, Sodium, Calcium, Sulfate), concentrations (200 mg), "
    "pack sizes (2 ampules x 1 mL), schedule codes (CII), stereochemistry prefixes (E-, R-, Z-), "
    "impurity/related compound suffixes, and IUPAC names in parentheses or brackets.\n"
    "- If the item name starts with a known drug name, that is the parent API "
    "(e.g. 'Atorvastatin Related Compound C' → 'Atorvastatin', 'Metformin Impurity A' → 'Metformin').\n"
    "- For chemical derivatives or isomers where no drug name appears, identify the well-known parent API "
    "(e.g. '1-Mononitroglycerin' → 'Nitroglycerin', '1,2-Dinitroglycerin' → 'Nitroglycerin').\n"
    "- Only return 'Unknown' if the parent API truly cannot be determined.\n"
    "- No prose, no explanation, no markdown fences. JSON only.\n\n"
    "Few-shot examples:\n"
    "Input: [1] Warfarin Sodium (5 mg)  [2] Atorvastatin Calcium (40 mg)  [3] Metformin Impurity A  "
    "[4] 1-Mononitroglycerin (2 ampules x 1 mL)  [5] Abacavir Sulfate (200 mg)\n"
    'Output: {"1": "Warfarin", "2": "Atorvastatin", "3": "Metformin", "4": "Nitroglycerin", "5": "Abacavir"}'
)

USER_TEMPLATE = (
    "Identify the parent API for each item below.\n\n"
    "{numbered_list}\n\n"
    "Return ONLY a JSON object mapping each bracket number to the parent API name."
)


def _parse_response(raw: str, items: list[str]) -> dict[str, str]:
    raw = re.sub(r"^```(?:json)?\s*", "", raw.strip())
    raw = re.sub(r"\s*```$", "", raw)
    parsed: dict[str, str] = json.loads(raw)
    return {
        item: (parsed.get(str(i + 1), "Unknown").strip() or "Unknown")
        for i, item in enumerate(items)
    }


def _build_messages(items: list[str]) -> list[dict]:
    numbered_list = "\n".join(f"[{i+1}] {name}" for i, name in enumerate(items))
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": USER_TEMPLATE.format(numbered_list=numbered_list)},
    ]


@tenacity.retry(
    wait=tenacity.wait_exponential(multiplier=1, min=5, max=60),
    stop=tenacity.stop_after_attempt(5),
    retry=tenacity.retry_if_exception_type(Exception),
    reraise=True,
)
def classify_batch(items: list[str]) -> dict[str, str]:
    """Send a batch of item names to the configured LLM backend and return item_name -> family."""
    messages = _build_messages(items)

    if config.BACKEND == "ollama":
        client = _get_ollama_client()
        response = client.chat.completions.create(
            model=config.OLLAMA_MODEL,
            messages=messages,
            max_tokens=800,
            temperature=0.0,
        )
        raw = response.choices[0].message.content
    else:
        client = _get_hf_client()
        response = client.chat_completion(messages=messages, max_tokens=800, temperature=0.0)
        raw = response.choices[0].message.content

    return _parse_response(raw, items)
