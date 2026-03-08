# --- Backend selection ---
# "hf"     : HuggingFace Serverless Inference API (requires HF_TOKEN env var)
# "ollama" : Local Ollama server (requires Ollama running on localhost)
BACKEND = "hf"

# --- HuggingFace settings (used when BACKEND = "hf") ---
HF_MODEL_ID = "Qwen/Qwen2.5-7B-Instruct"

# --- Ollama settings (used when BACKEND = "ollama") ---
OLLAMA_MODEL = "deepseek-r1:1.5b"
OLLAMA_BASE_URL = "http://localhost:11434/v1"

# --- Shared settings ---
BATCH_SIZE = 15
OUTPUT_COLUMN = "Item Family"
CACHE_FILE = ".family_cache.json"
