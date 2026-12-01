"""Ch 6 zero-shot evidence extraction (main method).

For each of the 132 NLS clauses and each dimension (scope, bindingness), asks
the LLM to quote the verbatim span(s) of the clause text that support the
value Chapter 5 already assigned. Extraction is never redone; this script
only locates evidence.

Char offsets are not requested from the model; they are computed here by
exact substring search (null when the quote is not verbatim — that failure
is what the later mechanical validation measures).

Usage (from the repo root):
    python3 -m src.evidence.extract_evidence [--config src/evidence/configs/0816.yaml]

or end-to-end (starts the vLLM server too):
    bash src/evidence/scripts/run_evidence_zeroshot.sh
"""

import argparse
import asyncio
import json
import re
from pathlib import Path

import yaml
from openai import AsyncOpenAI
from tqdm.asyncio import tqdm_asyncio

from src.data import load_nls_clauses
from src.data.paths import MNT_ROOT

PROMPTS_DIR = Path(__file__).parent / "prompts"
DEFAULT_CONFIG = Path(__file__).parent / "configs" / "0816.yaml"
DIMENSIONS = ("scope", "bindingness")


# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

def load_config(path: Path) -> dict:
    with open(path) as f:
        return yaml.safe_load(f)


def resolve_output(path_str: str) -> Path:
    """Relative output paths resolve under THESIS_MNT."""
    p = Path(path_str)
    return p if p.is_absolute() else MNT_ROOT / p


# ---------------------------------------------------------------------------
# Prompts
# ---------------------------------------------------------------------------

def build_prompt(dimension: str, clause: dict, prompt_files: dict) -> str:
    template = (PROMPTS_DIR / prompt_files[dimension]).read_text()
    # str.replace, not str.format: the templates contain literal JSON braces.
    value = clause["scope"] if dimension == "scope" else clause["bindingness"]
    return (
        template
        .replace("{article_num}", str(clause["article_num"]))
        .replace("{article_text}", clause["article_text"])
        .replace("{value}", value)
    )


# ---------------------------------------------------------------------------
# Response parsing
# ---------------------------------------------------------------------------

def _strip_thinking(text: str) -> str:
    if "</think>" in text:
        return text.split("</think>")[-1].strip()
    return text.strip()


def parse_response(raw: str) -> list | None:
    """Return the list of evidence objects, or None on parse failure."""
    raw = _strip_thinking(raw)
    json_match = re.search(r"\{[\s\S]*\}", raw)
    if not json_match:
        return None
    try:
        result = json.loads(json_match.group())
    except json.JSONDecodeError:
        return None
    if isinstance(result, dict) and isinstance(result.get("evidence"), list):
        return result["evidence"]
    return None


def locate_spans(items: list, article_text: str) -> None:
    """Add char_start/char_end to every span by exact substring search (in place)."""
    for item in items:
        for span in item.get("spans", []):
            quote = span.get("quote", "")
            idx = article_text.find(quote) if quote else -1
            span["char_start"] = idx if idx >= 0 else None
            span["char_end"] = idx + len(quote) if idx >= 0 else None


# ---------------------------------------------------------------------------
# Async LLM calls
# ---------------------------------------------------------------------------

async def call_one(client: AsyncOpenAI, model: str, prompt: str, cfg: dict) -> str:
    kwargs = {}
    # Qwen3.5 and later are hybrid-thinking models. The Ch 6 baseline
    # (Qwen3-30B-A3B-Instruct-2507) has no thinking mode, so it is switched off
    # here to keep the model comparison like-for-like; set enable_thinking in
    # the config to turn it back on.
    if "enable_thinking" in cfg:
        kwargs["extra_body"] = {
            "chat_template_kwargs": {"enable_thinking": cfg["enable_thinking"]}
        }
    response = await client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=cfg["max_tokens"],
        temperature=cfg["temperature"],
        **kwargs,
    )
    return response.choices[0].message.content.strip()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

async def main():
    parser = argparse.ArgumentParser(description="Ch 6 zero-shot evidence extraction")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG,
                        help="YAML run configuration")
    parser.add_argument("--output", help="Override config output path")
    parser.add_argument("--model", help="Override config model")
    parser.add_argument("--api-base", help="Override derived api_base")
    parser.add_argument("--max-tokens", type=int, help="Override config max_tokens")
    parser.add_argument("--limit", type=int, help="Override config limit (pilot run)")
    args = parser.parse_args()

    cfg = load_config(args.config)
    for key in ("output", "model", "limit"):
        if getattr(args, key) is not None:
            cfg[key] = getattr(args, key)
    if args.max_tokens is not None:
        cfg["max_tokens"] = args.max_tokens
    api_base = args.api_base or cfg.get("api_base") or f"http://localhost:{cfg['port']}/v1"

    clauses = load_nls_clauses()
    if cfg.get("limit"):
        clauses = clauses[: cfg["limit"]]
    print(f"Loaded {len(clauses)} NLS clauses (config: {args.config})")

    # One request per (clause, dimension), in a fixed order.
    prompt_files = cfg["prompts"]
    jobs = [(clause, dim) for clause in clauses for dim in DIMENSIONS]
    prompts = [build_prompt(dim, clause, prompt_files) for clause, dim in jobs]

    client = AsyncOpenAI(base_url=api_base, api_key="not-needed")
    tasks = [call_one(client, cfg["model"], p, cfg) for p in prompts]
    responses = await tqdm_asyncio.gather(*tasks, desc="Extracting", unit="req")

    # Assemble one record per clause.
    results = []
    n_parse_errors = 0
    stats = {dim: {"spans": 0, "verbatim": 0} for dim in DIMENSIONS}
    for i, clause in enumerate(clauses):
        record = {
            "document_name": clause["document_name"],
            "article_num": clause["article_num"],
            "article_link": clause["article_link"],
            "scope": [s.strip() for s in clause["scope"].split(",") if s.strip()],
            "bindingness": clause["bindingness"],
            "evidence": {},
        }
        for j, dim in enumerate(DIMENSIONS):
            raw = responses[i * len(DIMENSIONS) + j]
            items = parse_response(raw)
            if items is None:
                n_parse_errors += 1
                record["evidence"][dim] = {"parse_error": True, "raw": raw}
                continue
            locate_spans(items, clause["article_text"])
            for item in items:
                for span in item.get("spans", []):
                    stats[dim]["spans"] += 1
                    stats[dim]["verbatim"] += span["char_start"] is not None
            record["evidence"][dim] = {"parse_error": False, "items": items,
                                       "raw": raw}
        results.append(record)

    print(f"\nExtraction complete: {len(results)} clauses, "
          f"{n_parse_errors}/{len(jobs)} parse errors")
    for dim in DIMENSIONS:
        n, v = stats[dim]["spans"], stats[dim]["verbatim"]
        pct = 100 * v / n if n else 0.0
        print(f"  {dim}: {n} spans, {v} exact-verbatim ({pct:.1f}%)")

    out_path = resolve_output(cfg["output"])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    output = {
        "meta": {
            "task": "ch6_zeroshot_evidence_extraction",
            "config": str(args.config),
            "model": cfg["model"],
            "api_base": api_base,
            "temperature": cfg["temperature"],
            "max_tokens": cfg["max_tokens"],
            "prompts": dict(prompt_files),
            "n_clauses": len(clauses),
            "limit": cfg.get("limit"),
        },
        "results": results,
    }
    with open(out_path, "w") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    print(f"\nSaved to {out_path}")


if __name__ == "__main__":
    asyncio.run(main())
