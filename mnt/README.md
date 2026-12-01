# mnt/

Data and run outputs. The code resolves every relative path in a config under
this folder (or under `THESIS_MNT` when that variable is set). During the
thesis this folder was a mounted storage bucket, which is where the name comes
from.

## data/

| path | content |
|---|---|
| `bit/treaties/` | 3,290 bilateral investment treaties of EDIT, one row per treaty with the full XML (parquet) |
| `bit/articles/` | 45,947 articles parsed from those treaties (Hugging Face `save_to_disk` format) |
| `title2level_12.json` | article title -> Level 1 and Level 2 labels (2,514 titles) |
| `keywords2level_1234.json` | keyword -> Level 1 to Level 4 labels (702 keywords) |
| `all_levels.json` | the label hierarchy as a tree |
| `raw/category_configuration_09-08-2022_08-08-01.xlsx` | EDIT category spreadsheet the keyword mapping was built from |

Field descriptions and counts: `src/data/README.md`.

The 132 annotated NLS clauses are not here; they are in
`src/extraction/data/labeled/`.

## evidence/

Chapter 6 outputs, one JSON per method and model.

| files | method |
|---|---|
| `evidence_zeroshot*.json` | zero-shot LLM (three models; `_0818` are the runs reported in the thesis) |
| `evidence_rule.json` | keyword-rule baseline |
| `evidence_embed_qwen3_{0_6b,4b,8b}.json` | embedding retrieval |
| `evidence_qwen3_rerank_{0_6b,8b}.json` | reranking of the embedding candidates |
| `ch6_stats_0906.json` | every number quoted in Chapter 6 |
| `extraction_0914/` | Chapter 5 few-shot rerun with per-clause predictions |
| `*.log` | run logs |

## tool/

Chapter 7 outputs.

| path | content |
|---|---|
| `sel_0917/` | the frozen article-pair selections of datasets A, B and T |
| `{a,b,t}_0917_final_{30b,qwen36,qwen38}/` | the final run: nine folders, three datasets x three models. Each holds `sentence_pairs.json`, `pair_differences_<model>.json`, `keyword_recovery.json`, `tables/`, `manifest.json`, `run.log`, `timing.tsv`; A also has `nls_package.json` |
| `final_0917/` | model comparison (`comparison.md`), the thesis tables (`ch7_tables.tex`), logs |
| `ui_0917/` | the built comparison tool; open `index.html` |

## Not included

These files are too large for a Git repository or are intermediate files. The
code recreates the last three.

| path | size | what it is | how to get it |
|---|---|---|---|
| `data/edit-xml-treaties/`, `data/articles/` | 73 MB, 135 MB | the full EDIT corpus (4,064 treaties of all types, 107,057 articles), the input the BIT subset was filtered from | from the EDIT authors; only `src/data/build/` needs it |
| `evidence/evidence_embed_*_vectors.npz` | 65 to 259 MB each | chunk embeddings of the embedding method | `python -m src.evidence.embed_evidence` (GPU) |
| `tool/embeddings/` | 444 MB | Legal-BERT sentence vector cache | written by `src/tool/pipeline/pair_sentences.py` on first run |
| `tool/*/pair_differences_*.partial.jsonl` | 25 MB | generation checkpoints; the same answers are in the `.json` next to them | written by `explain_differences.py` |
| `vllm_server*.log` | | vLLM server logs | |

Some output files record the absolute paths of the machine they were written
on (for example `/workspace/thesis-code/mnt/...`). The code does not read these
fields.
