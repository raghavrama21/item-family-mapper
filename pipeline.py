"""
pipeline.py
CLI entry point for the pharmaceutical item family mapper.

Usage:
    python pipeline.py --input items.csv --name-col "Item Name" --output output.csv [--xlsx]
"""

import argparse
import json
import os
import sys
from pathlib import Path

import pandas as pd

import classifier
import config


def load_cache() -> dict[str, str]:
    if Path(config.CACHE_FILE).exists():
        with open(config.CACHE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_cache(cache: dict[str, str]) -> None:
    with open(config.CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump(cache, f, indent=2, ensure_ascii=False)


def chunk(lst: list, size: int):
    for i in range(0, len(lst), size):
        yield lst[i : i + size]


def run(input_path: str, name_col: str, output_path: str, xlsx: bool) -> None:
    df = pd.read_csv(input_path)

    if name_col not in df.columns:
        print(f"Error: column '{name_col}' not found. Available columns: {list(df.columns)}")
        sys.exit(1)

    all_items: list[str] = df[name_col].dropna().unique().tolist()
    cache = load_cache()

    uncached = [item for item in all_items if item not in cache]
    total_batches = (len(uncached) + config.BATCH_SIZE - 1) // config.BATCH_SIZE

    if uncached:
        print(f"Items to classify: {len(uncached)} ({total_batches} batches of up to {config.BATCH_SIZE})")
    else:
        print("All items found in cache — skipping API calls.")

    for batch_num, batch in enumerate(chunk(uncached, config.BATCH_SIZE), start=1):
        print(f"  Batch {batch_num}/{total_batches} ({len(batch)} items)...", end=" ", flush=True)
        try:
            result = classifier.classify_batch(batch)
            cache.update(result)
            save_cache(cache)
            print("done")
        except Exception as exc:
            print(f"FAILED: {exc}")
            print("Saving progress and exiting. Re-run to resume from cache.")
            sys.exit(1)

    # Map results back to the dataframe
    df[config.OUTPUT_COLUMN] = df[name_col].map(lambda x: cache.get(x, "Unknown") if pd.notna(x) else "")

    df.to_csv(output_path, index=False)
    print(f"\nOutput saved to: {output_path}")

    if xlsx:
        xlsx_path = str(Path(output_path).with_suffix(".xlsx"))
        df.to_excel(xlsx_path, index=False)
        print(f"Excel output saved to: {xlsx_path}")

    # Print a quick summary
    family_counts = df[config.OUTPUT_COLUMN].value_counts()
    print(f"\nFamilies found ({len(family_counts)} unique):")
    for family, count in family_counts.head(20).items():
        print(f"  {family}: {count} item(s)")
    if len(family_counts) > 20:
        print(f"  ... and {len(family_counts) - 20} more")


def main() -> None:
    parser = argparse.ArgumentParser(description="Map pharmaceutical item names to drug families using an LLM.")
    parser.add_argument("--input", required=True, help="Path to input CSV file")
    parser.add_argument("--name-col", default="Item Name", help="Column containing item names (default: 'Item Name')")
    parser.add_argument("--output", required=True, help="Path to output CSV file")
    parser.add_argument("--xlsx", action="store_true", help="Also write an Excel (.xlsx) output")
    args = parser.parse_args()

    if config.BACKEND == "hf" and not os.environ.get("HF_TOKEN"):
        print("Error: HF_TOKEN environment variable is not set.")
        print("Get a free token at https://huggingface.co/settings/tokens and run:")
        print("  export HF_TOKEN=hf_...")
        sys.exit(1)

    print(f"Backend: {config.BACKEND.upper()} — ", end="")
    if config.BACKEND == "ollama":
        print(f"model: {config.OLLAMA_MODEL}")
    else:
        print(f"model: {config.HF_MODEL_ID}")

    run(args.input, args.name_col, args.output, args.xlsx)


if __name__ == "__main__":
    main()
