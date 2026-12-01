# Automated Analysis of Differences in Standardized Legal Clauses

Code, data and results for the master's thesis of Yue Qiu (University of
Ottawa, School of Electrical Engineering and Computer Science, 2026).

The thesis analyses differences between clauses of bilateral investment
treaties (BITs) from the EDIT corpus. It has three parts, one per chapter:

| Chapter | Folder | What it does |
|---|---|---|
| 5 | `src/extraction/` | Assigns scope and bindingness values to 132 not-lowering-standards (NLS) clauses with four methods: keyword matching, POS tagging, zero-shot BERT, zero-shot and few-shot LLM. |
| 6 | `src/evidence/` | Locates the verbatim span of treaty text that supports each value: keyword rules, embedding retrieval with reranking, zero-shot LLM. |
| 7 | `src/tool/` | Comparison tool: pairs the sentences of two articles with Legal-BERT, asks an LLM to state each difference with verbatim quotes, and renders the result as a static site. |

## Open the comparison tool

The built site is in the repository. No install, no server:

```
open mnt/tool/ui_0917/index.html
```

or serve it:

```
python3 -m http.server -d mnt/tool/ui_0917 8080
```

It shows the output of the final run: three datasets (A, B, T) for each of
three models (Qwen3-30B-A3B-Instruct-2507, Qwen3.6-35B-A3B, Qwen3.8-27B).

## Repository layout

```
src/
  data/         corpus loaders (BIT treaties, articles, label hierarchy, NLS clauses)
  extraction/   Chapter 5: methods, prompts, labeled NLS data, result logs
  evidence/     Chapter 6: evidence methods, prompts, configs, statistics
  tool/         Chapter 7: pipeline, prompt, run configs, site source
mnt/            data and run outputs read and written by the code
  data/         BIT corpus and EDIT label hierarchy
  evidence/     Chapter 6 outputs
  tool/         Chapter 7 outputs and the built site (ui_0917/)
docs/
  xiang_algo_description.md   the sentence-pairing algorithm of Xiang et al. that Chapter 7 adapts
```

Each folder under `src/` has its own README. `mnt/README.md` lists every data
file and what is not included.

## Setup

Python 3.12.

```
pip install -r requirements.txt
python -m spacy download en_core_web_sm
python -m src.data.verify        # checks every data source; the two upstream sources report SKIP
```

All commands run from the repository root. The code reads and writes under
`mnt/`. To use another location, set `THESIS_MNT` (see `.env.example`).

The LLM steps use open models from Hugging Face served with vLLM and need a
GPU (the final run used one card with at least 100 GB of memory). The steps
below need no GPU.

## Reproduce without a GPU

```
# Chapter 5: keyword and POS baselines on the 117-clause test split
cd src/extraction
python run_evaluation.py keyword --data data/labeled/nls_test_117.json
python run_evaluation.py pos     --data data/labeled/nls_test_117.json
cd ../..

# Chapter 6: rule baseline, then every number quoted in the chapter
bash src/evidence/scripts/run_evidence_rule.sh
bash src/evidence/scripts/run_ch6_stats.sh

# Chapter 7: rebuild the site from the run outputs
bash src/tool/runs/0917_ui/run.sh
```

## Reproduce with a GPU

- Chapter 5: `src/extraction/README.md`
- Chapter 6: `bash src/evidence/scripts/run_evidence_zeroshot.sh <config>`,
  `python -m src.evidence.embed_evidence`, `python -m src.evidence.rerank_evidence`
- Chapter 7: `src/tool/README.md`

## Data

All data used by the code is in this repository. Nothing has to be downloaded
from the papers cited below.

### Annotated NLS clauses

The 132 NLS clauses with their scope and bindingness labels are in
`src/extraction/data/labeled/`:

| file | clauses | content |
|---|---:|---|
| `src/extraction/data/labeled/nls_merged_132.json` | 132 | all labeled clauses |
| `src/extraction/data/labeled/nls_test_117.json` | 117 | evaluation split |
| `src/extraction/data/labeled/nls_fewshot_15.json` | 15 | few-shot examples, 5 per bindingness class |

Each record has `document_name`, `article_num`, `article_link`,
`article_text`, `scope` and `bindingness`. Load them with
`load_nls_clauses()`, `load_nls_test()` and `load_nls_fewshot()` from
`src.data`. More detail: `src/extraction/README.md`.

This dataset was built for the paper below. The paper describes the dataset;
the data files themselves are the ones in this repository.

> Qiu, Y., Buracheuskaya, V., Alschner, W., Inkpen, D. (2026). Automating the
> Extraction and Description of Differences within Standardized Legal Clauses.
> *30th International Conference Information Visualisation (IV)*. IEEE.

### Treaty corpus and label hierarchy

| path | content |
|---|---|
| `mnt/data/bit/treaties/` | 3,290 bilateral investment treaties, full XML |
| `mnt/data/bit/articles/` | 45,947 articles parsed from those treaties |
| `mnt/data/title2level_12.json` | article title -> Level 1 and Level 2 labels |
| `mnt/data/keywords2level_1234.json` | keyword -> Level 1 to Level 4 labels |
| `mnt/data/all_levels.json` | the label hierarchy as a tree |

Load them with `load_treaties()`, `load_articles()`, `load_title2level()`,
`load_keywords2level()` and `load_all_levels()` from `src.data`. Fields and
counts: `src/data/README.md`.

These files are the BIT subset of the Electronic Database of Investment
Treaties (EDIT), described in:

> Alschner, W., Elsig, M., Polanco, R. (2021). Introducing the Electronic
> Database of Investment Treaties (EDIT): The Genesis of a New Database and
> Its Use. *World Trade Review*, 20(1), 73-94.
> https://doi.org/10.1017/S147474562000035X

### Run outputs

Chapter 6 outputs are in `mnt/evidence/`, Chapter 7 outputs in `mnt/tool/`.
`mnt/README.md` lists every file and the files that are not included.

## Citation

```
@mastersthesis{qiu2026thesis,
  author = {Qiu, Yue},
  title  = {Automated Analysis of Differences in Standardized Legal Clauses},
  school = {University of Ottawa},
  year   = {2026}
}
```
