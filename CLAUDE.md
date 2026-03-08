# Project: Pharmaceutical Item Family Mapper

## What This Project Does

Takes a CSV of pharmaceutical reference standard / impurity item names and uses an LLM to assign each item to its parent drug family (Active Pharmaceutical Ingredient name).

**Example input → output:**
```
"Abacavir Related Compound A (20 mg) [4-(2,6-diamino-9H-purin-9-yl)cyclopent-2-enyl]methanol" → "Abacavir"
"Warfarin Sodium (5 mg)"                                                                        → "Warfarin"
"1-Mononitroglycerin (2 ampules x 1 mL)"                                                        → "Nitroglycerin"
"(Z)-N'-Methylmeloxicam (30 mg) ((...long IUPAC...))"                                           → "Meloxicam"
```

No hard-coded rules — the LLM is the pharmaceutical expert.

---

## Files

| File | Purpose |
|---|---|
| `pipeline.py` | CLI entry point. Reads CSV, batches items, calls classifier, writes output. |
| `classifier.py` | LLM interface. Builds prompts, calls HF or Ollama backend, parses JSON response. |
| `config.py` | All settings: backend, model IDs, batch size, output column name. |
| `requirements.txt` | Python dependencies. |
| `sample.csv` | 13-item test set covering a range of naming conventions. |
| `.family_cache.json` | Auto-generated. Caches item → family mappings to avoid re-calling the API. |

---

## Architecture

```
input.csv
    ↓
pipeline.py  — reads CSV, deduplicates items, loads cache
    ↓
classifier.py — batches items ([1] name, [2] name...), sends to LLM, parses JSON response
    ↓
.family_cache.json  — saved after every batch (crash-safe)
    ↓
output.csv  — original columns + "Item Family" column appended
```

---

## Key Design Decisions

### Prompt design
- Items are sent in numbered bracket format `[1] item  [2] item` (not `1. item`) — dot notation caused the model to confuse list numbers with numbers inside IUPAC names like `1,1-dioxide`
- LLM returns a positional JSON object `{"1": "Warfarin", "2": "Metformin", ...}` keyed by bracket number, not by item name — this avoids the model truncating long item names when echoing them back
- Few-shot examples are baked into the system prompt covering the most common edge cases

### Prompt rules (in `classifier.py` SYSTEM_PROMPT)
- Strip salt forms (Hydrochloride, Sodium, Calcium, Sulfate)
- Strip concentrations, pack sizes, dosage forms
- Strip related compound / impurity suffixes
- Strip IUPAC names in brackets/parentheses
- Strip stereochemistry prefixes (E-, R-, S-, Z-) unless part of INN
- Strip DEA schedule codes (CII, CIII)
- Use common INN parent name, not literal chemical derivative name (`1,2-Dinitroglycerin` → `Nitroglycerin`)
- If the drug name appears at the start of the item name, always use it (`Atorvastatin Related Compound C` → `Atorvastatin`)
- Never return a pharmacological class (`Statins`, `Biguanides`) — always a specific drug name
- Return `Unknown` only if truly unidentifiable

### CSV quoting
- Item names containing commas (very common in IUPAC names like `[1,2]thiazine`, `2,6-diamino`) must be quoted in the CSV — unquoted commas cause pandas to silently truncate item names. Always generate input CSVs with all fields quoted.

### Caching
- `.family_cache.json` is written after every batch so the pipeline is resumable after a crash or interruption
- Re-running the same command skips already-cached items instantly

---

## Backends

### HuggingFace Serverless Inference (default)
- Free with a HuggingFace token (`HF_TOKEN` env var)
- Rate-limited to ~30 req/min on the free tier
- Retries with exponential backoff via `tenacity`

### Ollama (local)
- No token, no rate limits, fully offline
- Requires Ollama installed and `ollama serve` running
- Uses the OpenAI-compatible API at `http://localhost:11434/v1`

Switch between them in `config.py`:
```python
BACKEND = "hf"      # or "ollama"
```

---

## Models Tested

| Model | Backend | Score (13-item test) | Notes |
|---|---|---|---|
| `Qwen/Qwen2.5-7B-Instruct` | HF | **12/13** | Best overall — recommended default |
| `deepseek-ai/DeepSeek-V3-0324` | HF | 11/13 | More conservative on ambiguous cases |
| `ChemDFM-v1.0-13B-GGUF` | Ollama | ✗ | Returns pharmacological classes, not drug names |
| `deepseek-r1:1.5b` | Ollama | ✗ | Too small; misinterprets "API" as software term |

Chemistry-specialist models (ChemLLM, ChemDFM) are NOT available on HF Serverless Inference and perform poorly on instruction-following tasks via Ollama GGUF. A well-prompted general LLM (Qwen) outperforms them for this use case.

---

## Known Limitations

- **Pure IUPAC-only names with no common INN**: e.g. `2,4-Disulfamyl-5-Trifluoromethylaniline` returns `Unknown` — no model tested identified it as a Hydrochlorothiazide metabolite without additional context
- **CSV comma handling**: Input files must properly quote fields containing commas. This is a data preparation responsibility, not handled by the pipeline automatically

---

## Running It

```bash
pip install -r requirements.txt
export HF_TOKEN=hf_...

python pipeline.py --input your_file.csv --name-col "Item Name" --output output.csv --xlsx
```

To change model or backend, edit `config.py`.
