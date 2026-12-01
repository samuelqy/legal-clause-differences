# src/

One folder per thesis chapter, plus the shared data loaders. All commands run
from the repository root (`python -m src.<package>.<module>`), except the
Chapter 5 scripts, which run from `src/extraction/`.

```
data/          corpus access: load_treaties / load_articles (BIT only), the label
               hierarchy, the NLS clauses; verify.py checks every source
extraction/    Chapter 5: value extraction on the 132 NLS clauses
  method_keyword/  keyword matching
  method_pos/      POS tagging (spaCy)
  method_bert/     zero-shot NLI (RoBERTa / BERT / DistilBERT)
  method_llm/      zero-shot and few-shot LLM (Qwen3) + prompts/
  run_evaluation.py, compute_perclass.py, predict_fewshot.py
  data/            nls_articles.json, labeled/ (fewshot_15, test_117, merged_132),
                   indices/, splits/
  analysis/        evaluation and figure scripts
  results/         per-method result logs
evidence/      Chapter 6: evidence grounding, the verbatim span supporting each value
  extract_evidence.py   zero-shot LLM
  rule_evidence.py      keyword-rule baseline
  embed_evidence.py     embedding retrieval
  rerank_evidence.py    cross-encoder reranking of the embedding candidates
  ch6_stats.py          every number quoted in the chapter
  configs/, prompts/, scripts/
tool/          Chapter 7: the comparison tool
  pipeline/    pair selection, sentence pairing, LLM difference statements, checks, tables
  ui/          the static site and its build script
  prompts/     the generation prompt
  runs/        configs and runners of the final run and the site build
  scripts/     vLLM server helpers, fixture checks
```

Data and run outputs are under `mnt/` at the repository root; see
`mnt/README.md`.
