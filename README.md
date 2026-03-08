# Pharmaceutical Item Family Mapper

A data pipeline that reads a CSV of pharmaceutical item names and uses a free LLM to automatically assign each item to its parent drug family (Active Pharmaceutical Ingredient).

**Example:**

| Item Name | Item Family |
|---|---|
| Abacavir Related Compound A (20 mg) [...] | Abacavir |
| Warfarin Sodium (5 mg) | Warfarin |
| 1-Mononitroglycerin (2 ampules x 1 mL) | Nitroglycerin |

---

## Prerequisites

- Python 3.10 or higher
- One of the two supported backends (see below)

---

## Backends

The pipeline supports two interchangeable backends, configured in `config.py`:

| Backend | Model (default) | Requires | Cost |
|---|---|---|---|
| `hf` | `Qwen/Qwen2.5-7B-Instruct` | HuggingFace token | Free (rate-limited) |
| `ollama` | Any Ollama model | Ollama installed locally | Free (local) |

Switch between them by editing one line in `config.py`:
```python
BACKEND = "hf"      # HuggingFace Serverless Inference
BACKEND = "ollama"  # Local Ollama server
```

---

## Setup

### Install Dependencies

```bash
pip install -r requirements.txt
```

---

### Option A — HuggingFace Backend (default)

1. Create a free account at [huggingface.co](https://huggingface.co)
2. Go to [huggingface.co/settings/tokens](https://huggingface.co/settings/tokens) → **New token** → **Read** access
3. Set the token in your terminal:

**Mac / Linux:**
```bash
export HF_TOKEN=hf_your_token_here
```

**Windows (Command Prompt):**
```cmd
set HF_TOKEN=hf_your_token_here
```

**Windows (PowerShell):**
```powershell
$env:HF_TOKEN="hf_your_token_here"
```

---

### Option B — Ollama Backend (local, no token needed)

1. Install Ollama:
```bash
# Mac / Linux
curl -fsSL https://ollama.com/install.sh | sh
```
For Windows, download the installer from [ollama.com](https://ollama.com).

2. Pull a model (choose one):
```bash
ollama pull mistral          # Good general model, ~4 GB
ollama pull llama3.2         # Meta's Llama 3.2, ~2 GB
```

3. Start the Ollama server (leave this terminal open):
```bash
ollama serve
```

4. In `config.py`, set:
```python
BACKEND = "ollama"
OLLAMA_MODEL = "mistral"    # or whichever model you pulled
```

To remove a model and free up space:
```bash
ollama rm <model-name>
ollama list   # see what's installed
```

---

## Prepare Your Input CSV

Your CSV must have one column containing the pharmaceutical item names (any column name works).

**Important:** Item names containing commas (common in IUPAC names like `2,6-diamino...`) must be quoted in the CSV. The safest approach is to quote all fields:

```csv
"Item Name"
"Abacavir Sulfate (200 mg)"
"Abacavir Related Compound A (20 mg) [4-(2,6-diamino-9H-purin-9-yl)cyclopent-2-enyl]methanol"
"Warfarin Sodium (5 mg)"
```

A ready-to-use example file is included: `sample.csv`

---

## Run the Pipeline

**Basic usage:**
```bash
python pipeline.py --input your_file.csv --name-col "Item Name" --output output.csv
```

**Also export to Excel:**
```bash
python pipeline.py --input your_file.csv --name-col "Item Name" --output output.csv --xlsx
```

**Arguments:**

| Argument | Required | Description |
|---|---|---|
| `--input` | Yes | Path to your input CSV file |
| `--name-col` | No | Name of the column containing item names (default: `Item Name`) |
| `--output` | Yes | Path for the output CSV file |
| `--xlsx` | No | Also write an Excel `.xlsx` file alongside the CSV |

**Try with the included sample:**
```bash
python pipeline.py --input sample.csv --name-col "Item Name" --output sample_output.csv --xlsx
```

---

## Output

The output CSV contains all original columns plus an **`Item Family`** column appended:

```csv
"Item Name","Item Family"
"Abacavir Sulfate (200 mg)","Abacavir"
"Warfarin Sodium (5 mg)","Warfarin"
```

Items where no parent drug could be identified will show `Unknown`.

---

## Caching

Results are saved to `.family_cache.json` after every batch. If the pipeline is interrupted mid-run, re-run the same command — it will skip already-processed items and resume from where it left off.

To force a full re-run from scratch, delete the cache:
```bash
rm .family_cache.json        # Mac / Linux
del .family_cache.json       # Windows
```

---

## Rate Limits (HF backend only)

The free HuggingFace Serverless Inference API allows ~30 requests/minute. Items are batched in groups of 15, so:

| Dataset size | Estimated time |
|---|---|
| < 500 items | ~2 minutes |
| 500 – 5,000 items | ~5–20 minutes |
| 5,000 – 10,000 items | ~20–45 minutes |

The pipeline handles rate limiting automatically with retries. The Ollama backend has no rate limits.

---

## Configuration

Edit `config.py` to change any setting:

```python
# Switch backend: "hf" or "ollama"
BACKEND = "hf"

# HuggingFace model (used when BACKEND = "hf")
HF_MODEL_ID = "Qwen/Qwen2.5-7B-Instruct"

# Ollama model (used when BACKEND = "ollama")
OLLAMA_MODEL = "mistral"
OLLAMA_BASE_URL = "http://localhost:11434/v1"

# Shared
BATCH_SIZE = 15               # Items per API call
OUTPUT_COLUMN = "Item Family" # Name of the output column
CACHE_FILE = ".family_cache.json"
```

**Models tested:**

| Model | Backend | Score (14-item test set) |
|---|---|---|
| `Qwen/Qwen2.5-7B-Instruct` | HF | 12/13 ✓ — **recommended** |
| `deepseek-ai/DeepSeek-V3-0324` | HF | 11/13 |

---

## File Structure

```
item-family-mapper/
├── pipeline.py          # Entry point — run this
├── classifier.py        # LLM classification logic
├── config.py            # Model and backend settings
├── requirements.txt     # Python dependencies
├── sample.csv           # Example input file
└── .family_cache.json   # Auto-generated cache (created on first run)
```
