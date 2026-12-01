# src/extraction: Chapter 5, value extraction

Assigns two values to each not-lowering-standards (NLS) clause: scope (the
policy domains protected, multi-label) and bindingness (mandatory, hortatory
or aspirational). This is the code of the IV 2026 paper (Qiu, Buracheuskaya,
Alschner, Inkpen), reused for the thesis.

## Data

`data/labeled/`, hand-annotated:

| file | clauses | use |
|---|---:|---|
| `nls_merged_132.json` | 132 | all labeled clauses |
| `nls_fewshot_15.json` | 15 | few-shot pool, 5 per bindingness class |
| `nls_test_117.json` | 117 | evaluation split, disjoint from the few-shot pool |

Each record has `document_name`, `article_num`, `article_link`,
`article_text`, `scope`, `bindingness`. The files `nls_labeled_{20,32,80}.json`,
`indices/` and `splits/` are the annotation batches the 132 clauses were
labeled in.

## Methods

| method | code | model |
|---|---|---|
| keyword matching | `method_keyword/extract.py` | none |
| POS tagging | `method_pos/extract.py` | spaCy `en_core_web_sm` |
| zero-shot BERT | `method_bert/` | RoBERTa-large-MNLI, BERT, DistilBERT |
| zero-shot LLM | `method_llm/extract.py` | Qwen3 (0.6B, 4B, 8B) |
| few-shot LLM | `method_llm/extract_fewshot.py` | Qwen3-4B-Instruct-2507, 1 / 3 / 5 shots |

Prompts: `method_llm/prompts/`.

## Run

From `src/extraction/`:

```
python run_evaluation.py keyword --data data/labeled/nls_test_117.json
python run_evaluation.py pos     --data data/labeled/nls_test_117.json
python run_evaluation.py bert    --data data/labeled/nls_test_117.json
python run_evaluation.py llm         --data data/labeled/nls_test_117.json -m Qwen/Qwen3-4B-Instruct-2507
python run_evaluation.py llm_fewshot --data data/labeled/nls_test_117.json -m Qwen/Qwen3-4B-Instruct-2507 -n 5
```

`-v` prints per-clause results, `-b` evaluates bindingness only. The LLM
methods load the model in-process with vLLM and need a GPU; the tensor-parallel
setting is in `method_llm/extract.py` and `method_llm/extract_fewshot.py`.

Metrics: scope is scored with micro F1, exact match, precision and recall;
bindingness with accuracy, macro F1 and per-class precision, recall and F1
(`compute_perclass.py`).

## Per-clause predictions of the 5-shot run

`predict_fewshot.py`, `scripts/run_0914_predictions.sh` and
`configs/0914*.yaml` rerun the 5-shot Qwen3-4B-Instruct-2507 method and save
per-clause predictions, raw responses, a bindingness confusion matrix and the
misclassified clauses:

```
bash src/extraction/scripts/run_0914_predictions.sh src/extraction/configs/0914.yaml   # from the repository root
```

## Results

`results/` holds the output of every run: one `.txt` per method and model,
`perclass_metrics.txt`, `organized_tables.md`,
`predictions_fewshot_5shot_Qwen3-4B-Instruct-2507.json`,
`confusion_fewshot_5shot.txt`. `results/old/` holds runs with models that the
thesis does not report (Llama, larger Qwen3). `results/prompt_v*.txt` are the
runs of earlier prompt versions.

## Figures

`analysis/generate_figures.py` and `analysis/generate_figures_v2.py` draw the
scope and bindingness figures (distribution, timeline, lattice, first
appearance).
