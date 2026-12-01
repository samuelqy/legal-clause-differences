"""Write the nine YAML configs of the final Chapter 7 run (0917_final).

Three models x three datasets (A, B, T), full runs only. Everything the
three models share (selection manifests, segmentation, embedding, pairing,
prompt v4, decoding, steps 4 and 5, the single port 8000 and the single
GPU device 0) is written once here; the per-model block (model id,
thinking switch, server flags, output directories, Chapter 6 evidence file)
comes from MODELS. The box has one card, so the three models run one after
another (run_all.sh), each on the same port and device. The generated
files are committed next to this script so that every run reads a plain
YAML; rerun this script only to regenerate them after editing it.

    python3 src/tool/runs/0917_final/make_configs.py
"""

from pathlib import Path

HERE = Path(__file__).resolve().parent
DATE = "0917"
RUN = "0917_final"
SEL = "tool/sel_0917"          # frozen selection manifests, shared by the three models
PORT = 8000                    # one server at a time: every model on the same port ...
CUDA = "0"                     # ... and the same (only) card

MODELS = {
    "30b": {
        "model": "Qwen/Qwen3-30B-A3B-Instruct-2507",
        "slug": "qwen3_30b_a3b_instruct_2507",
                "thinking": None,            # Instruct-2507 has no thinking mode
        "moe": True, "max_num_seqs": None,
        "evidence_file": "evidence/evidence_zeroshot_0818.json",
        "evidence_model": "Qwen3-30B-A3B-Instruct-2507",
        "server_note": (
            "# Qwen3-30B-A3B is a MoE (3B active), about 60 GB bf16: TP=1 needs one card\n"
            "# with >= 80 GB."),
    },
    "qwen36": {
        "model": "Qwen/Qwen3.6-35B-A3B",
        "slug": "qwen3_6_35b_a3b",
                "thinking": False,
        "moe": True, "max_num_seqs": 256,
        "evidence_file": "evidence/evidence_zeroshot_qwen3_6_35b_a3b_0818.json",
        "evidence_model": "Qwen3.6-35B-A3B",
        "server_note": (
            "# Qwen3.6-35B-A3B is a hybrid Mamba/attention MoE (3B active), about 70 GB\n"
            "# bf16: TP=1 needs one card with >= 100 GB (an H200 fits; an 80 GB card does\n"
            "# not). Same flags as Ch 6 (0818_qwen36.yaml)."),
    },
    "qwen38": {
        "model": "Qwen/Qwen3.8-27B",
        "slug": "qwen3_8_27b",
                "thinking": False,
        "moe": False, "max_num_seqs": 256,
        "evidence_file": "evidence/evidence_zeroshot_qwen3_8_27b_0818.json",
        "evidence_model": "Qwen3.8-27B",
        "server_note": (
            "# Qwen3.8-27B is dense, about 54 GB bf16: TP=1 needs one card with >= 80 GB.\n"
            "# Same flags as Ch 6 (0818_qwen38.yaml)."),
    },
}

TYPES = """    clause_types:
      - Expropriation
      - Transfers
      - National Treatment
      - Most-Favoured-Nation Treatment
      - General Exception Clause"""

SEG_EMB_PAIR = """# --- Sentence extraction (Xiang et al. Step 1, first-word bug fixed) -------
segmentation:
  min_words: 5            # fragments under 5 words never enter the matrix

# --- Embedding (Xiang et al. Step 2) --------------------------------------
embedding:
  model: nlpaueb/legal-bert-base-uncased
  batch_size: 128
  max_seq_length: 256
  device: cuda            # falls back to cpu when no GPU is visible
  cache_dir: tool/embeddings   # one .npz per model, keyed by sentence text; covers the corpus

# --- Sentence pairing (Xiang et al. Step 4, thresholds unchanged) ---------
pairing:
  identical_min: 0.999    # above this the two sentences are the same text
  match_min: 0.8          # candidate band [0.8, 1.0)
  match_max: 1.0
  # A pair above identical_min whose texts are not the same string is matched
  # (near_identical: true) and generated; exact string matches bypass the LLM.
  near_identical_to_matched: true
"""

KEYWORD = """# --- Keyword recovery (step 5, experiment 1) ------------------------------
keyword_recovery:
  # Types with a keyword vocabulary. General Exception (0 keywords) and NLS
  # are excluded by construction.
  clause_types:
    - Expropriation
    - Transfers
    - National Treatment
    - Most-Favoured-Nation Treatment
  lemmatizer: spacy       # spacy (en_core_web_sm) with suffix-stemmer fallback
  output: {out}/keyword_recovery.json

# --- Tables and manifest (step 5) -----------------------------------------
report:
  tables_dir: {out}/tables
  manifest: {out}/manifest.json
"""


def generation(m: dict, out: str, ds: str, tag: str) -> str:
    lines = ["# --- Generation (step 3), prompt v4, identical for the three models --------",
             f"model: {m['model']}"]
    if m["thinking"] is not None:
        lines += ["# Qwen3.5+ are hybrid-thinking models. The 30B-A3B Instruct-2507 has no",
                  "# thinking mode, so thinking is switched off to keep the three models",
                  "# like-for-like (same switch as Ch 6).",
                  f"enable_thinking: {'true' if m['thinking'] else 'false'}"]
    lines += [f"port: {PORT}                # api_base is derived: http://localhost:<port>/v1; "
              f"one server at a time, the same port for every model",
              "temperature: 0",
              "max_tokens: 1200             # explanations of one to three sentences plus the quote lists",
              "prompt: sentence_difference_v4.txt",
              "prompt_version: v4_0917",
              "# Keyword tags are withheld from the prompt so they stay an independent check.",
              "include_keyword_hint: false",
              "# Run safeguards: at most this many requests open at once, and every answer",
              "# appended to <output>.partial.jsonl so a rerun resumes after a crash.",
              "concurrency: 64",
              f"output: {out}/pair_differences_{m['slug']}.json"]
    if ds == "t":
        a_dir = f"tool/a_{RUN}_{tag}"
        b_dir = f"tool/b_{RUN}_{tag}"
        lines += ["# Answers for (sentence pair, clause type) items already produced under prompt",
                  "# v4 by THIS model for A or B are copied into this run's checkpoint, not",
                  "# requested again. Never point these at another model or another prompt.",
                  "reuse_checkpoints:",
                  f"  - {a_dir}/pair_differences_{m['slug']}.partial.jsonl",
                  f"  - {b_dir}/pair_differences_{m['slug']}.partial.jsonl"]
    lines += ["", "server:", m["server_note"],
              f"  cuda_visible_devices: \"{CUDA}\"   # the box has one card; run_all.sh runs the models one after another",
              "  max_model_len: 8192",
              "  tensor_parallel_size: 1",
              "  gpu_memory_utilization: 0.9"]
    if m["max_num_seqs"]:
        lines += ["  # Hybrid Mamba/attention model: cap the batch (Ch 6 ran with 256).",
                  f"  max_num_seqs: {m['max_num_seqs']}"]
    if m["moe"]:
        lines += ["  # MoE model: vLLM on Blackwell auto-selects the FlashInfer CUTLASS MoE kernel,",
                  "  # whose JIT needs nvcc >= 12.9; Triton is the portable path.",
                  "  moe_backend: triton"]
    lines += ["  # FlashInfer sampler switch kept for Blackwell boxes with CUDA 12.8; greedy",
              "  # decoding never uses it.",
              "  env:",
              "    VLLM_USE_FLASHINFER_SAMPLER: \"0\"", ""]
    return "\n".join(lines) + "\n"


def header(ds: str, tag: str, m: dict) -> str:
    name = {"a": "dataset A", "b": "dataset B", "t": "dataset T"}[ds]
    what = {"a": "the frozen seeded sample of the Canadian pool and the NLS pool",
            "b": "the frozen first 100 ranked pairs per type (500 article pairs)",
            "t": "the five frozen treaty pairs, whole treaties side by side"}[ds]
    out = f"tool/{ds}_{RUN}_{tag}"
    return (f"# Ch 7 final run, {name} (2026-09-17): {what},\n"
            f"# generated with {m['model']} on prompt v4 (sentence_difference_v4.txt,\n"
            f"# grounding as quote lists, no shared spans);\n"
            f"# runner src/tool/runs/{RUN}/run.sh; the three model configs of one dataset\n"
            f"# differ only in the model, its thinking switch, server flags,\n"
            f"# output directory ({out}/) and, for A, the Chapter 6 evidence file of the\n"
            f"# same model. Selection, matching, prompt and decoding are held fixed.\n"
            f"# Relative paths resolve under THESIS_MNT.\n")


def config_a(tag: str) -> str:
    m = MODELS[tag]
    out = f"tool/a_{RUN}_{tag}"
    return header("a", tag, m) + f"""
dataset: A

# --- Pair selection ------------------------------------------------------
# The frozen manifest is authoritative (written once by select_pairs.py with
# seed 20260917, shared by the three models): 100 article pairs per generic
# type sampled from every cross-treaty pair of the Canadian pool (party ISO
# code CAN, 300-6000 chars), plus 100 pairs sampled from every pair of the
# resolved NLS clauses. `sample` records how the manifest was made; step 1
# reads the manifest and checks every pair against this pool.
pools:
  selection_manifest: {SEL}/a_selected_pairs.json
  generic:
{TYPES}
    country_code: CAN
    min_chars: 300
    max_chars: 6000
    sample:
      article_pairs_per_type: 100
      seed: 20260917
  nls:
    enabled: true
    sample:
      article_pairs: 100

{SEG_EMB_PAIR}
# All manifest pairs (a number here would keep only the first N per clause type).
limit: null

sentence_pairs_output: {out}/sentence_pairs.json

{generation(m, out, "a", tag)}
# --- NLS packaging (step 4) -----------------------------------------------
# The Chapter 6 zero-shot evidence of the same model.
nls_package:
  evidence_file: {m['evidence_file']}
  evidence_model: {m['evidence_model']}
  output: {out}/nls_package.json

{KEYWORD.format(out=out)}"""


def config_b(tag: str) -> str:
    m = MODELS[tag]
    out = f"tool/b_{RUN}_{tag}"
    return header("b", tag, m) + f"""
dataset: B

# --- Pair selection ------------------------------------------------------
# The five generic types over every treaty (country_code null), same length
# bounds as dataset A. `selected_pairs` is the frozen manifest written once by
# select_pairs.py from `freeze`: the first 100 pairs per type of the existing
# 2026-09-08 ranking (edit density + keyword disagreement, at most 5 pairs
# per treaty), in rank order. No re-ranking; the same 500 pairs as the 0915
# and 0917 model runs. Step 1 reads exactly those pairs.
pools:
  generic:
{TYPES}
    country_code: null
    min_chars: 300
    max_chars: 6000
    selected_pairs: {SEL}/b_selected_pairs.json
    freeze:
      source: tool/b_0907/selected_pairs.json
      pairs_per_type: 100
  nls:
    enabled: false

{SEG_EMB_PAIR}
# All manifest pairs (a number here would keep only the first N per clause type).
limit: null

sentence_pairs_output: {out}/sentence_pairs.json

{generation(m, out, "b", tag)}
{KEYWORD.format(out=out)}"""


TREATY_PAIRS = """      - label: "Argentina - Canada BIT (1991) vs Barbados - Canada BIT (1996)"
        a: b2771579-ebf6-420a-8293-9cb581590fc1
        b: 36b7e9b1-ed28-4eb4-b5f8-1b348d9f1ace
      - label: "Canada - Czech Republic BIT (1990) vs Canada - Czech Republic BIT (2009)"
        a: 7c3dc606-4f94-4d17-b1c2-e399592906f1
        b: 8040545e-ff6d-4e90-8e3e-e2b3348cf90a
      - label: "Canada - Latvia BIT (1995) vs Canada - Latvia BIT (2009)"
        a: a73af104-2ef6-4064-8456-46c2dc0c5ca1
        b: b05d7dd4-75ef-4ee2-80c7-54a507209748
      - label: "Canada - China BIT (2012) vs Canada - Hong Kong, China SAR BIT (2016)"
        a: d2554820-6f2a-439a-982f-87ef12f12348
        b: 99aa1d21-e392-4129-ad10-80daf3a33552
      - label: "Canada Model BIT (2004) vs Canada Model FIPA (2021)"
        a: d15e4f5d-0310-4db4-a1ed-85e5d19f8ee1
        b: df095419-503c-4721-81aa-a244792816c5"""


def config_t(tag: str) -> str:
    m = MODELS[tag]
    out = f"tool/t_{RUN}_{tag}"
    return header("t", tag, m) + f"""
dataset: T

# --- Pair selection ------------------------------------------------------
# Five Canadian treaty pairs, the
# same demonstration selection as the 0912, 0915 and 0917 runs. Every article
# of each treaty; two articles are aligned when they share a Level-2 label
# (clause_type = that label, keyword tags as in A), else when their titles are
# equal after case folding (clause_type = the title, no keyword vocabulary).
# Articles under min_chars are not paired; unaligned articles are listed in
# sentence_pairs.json stats.selection.treaty_pairs. `manifest` is the frozen
# list of aligned article pairs (select_pairs.py); step 1 checks it reproduces
# them exactly.
pools:
  treaty_pairs:
    manifest: {SEL}/t_selected_pairs.json
    min_chars: 100
    pairs:
{TREATY_PAIRS}
  nls:
    enabled: false

{SEG_EMB_PAIR}
# All aligned article pairs (a number here would keep only the first N per clause type).
limit: null

sentence_pairs_output: {out}/sentence_pairs.json

{generation(m, out, "t", tag)}
{KEYWORD.format(out=out)}"""


def main():
    builders = {"a": config_a, "b": config_b, "t": config_t}
    written = []
    for tag in MODELS:
        for ds, build in builders.items():
            name = f"{DATE}_{ds}_{tag}.yaml"
            (HERE / name).write_text(build(tag))
            written.append(name)
    print("\n".join(written))


if __name__ == "__main__":
    main()
