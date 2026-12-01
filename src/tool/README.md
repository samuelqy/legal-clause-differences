# src/tool: Chapter 7, the comparison tool

Two clauses of the same type from two treaties, side by side: sentence
pairing with Legal-BERT, an LLM statement of each difference grounded in
verbatim quotes, and a static site that renders the precomputed output.
The final run uses prompt v4, frozen selections and three models. Earlier versions (plans, prompts, runs) are not included (see History).

The pipeline adapts Xiang et al.: their Step 1 (sentence extraction, first-word
bug fixed) and Steps 2 and 4 (Legal-BERT, greedy sentence matching) are kept;
Step 3 (embedding article alignment) is replaced by the shared Level-2 label;
Step 5 (score bands) is replaced by Level-3 keyword agreement, withheld from
the prompt so it stays an independent check; the LLM step is new.

## Layout

```
pipeline/     the pipeline modules, shared by every run
  select_pairs.py            step 0: freeze a dataset's article-pair selection into a manifest
                             (A: seeded sample; B: first 100 ranked per type; T: alignment record)
  build_pairs.py             article pair selection: country pool, NLS pool, dataset B's
                             selected pairs, dataset T's whole-treaty alignment, frozen manifests
  segment.py                 sentence extraction, keyword tagging, agreement
  spans.py                   verbatim-span location
  pair_sentences.py          step 1: Legal-BERT pairing (identical / matched / unmatched)
  explain_differences.py     step 3: LLM generation + mechanical checks; resumable
  package_nls.py             step 4: NLS gold values + Ch 6 evidence + example index
  rank_pairs.py              dataset B: score ~9.0M corpus-wide pairs, keep the top
  eval_keyword_recovery.py   step 5: keyword recovery
  report_stats.py            step 5: thesis tables + manifest
ui/           the site
  build_ui.py                slims pipeline outputs into data/*.js, copies the page
  index.html                 the page (no build step, opens from file://)
  cosine_bins.js             node script: verdicts by cosine bin over a built site
  screenshot.mjs             node script: thesis figure screenshots of the built site
                             via headless Chrome (commands in its header)
prompts/      sentence_difference_v4.txt (current; v2 and v3 archived;
              SHA-256 4020cb1a4c6475c3936bd8fda460a0a04b0c1e361a2dd096f6c59f66d7b7df1f)
scripts/      lib_vllm.sh (server start / reuse, timing), server_config.py,
              check_v4_fixtures.py (parse / validate / report checks on hand-written v4 answers)
runs/         one folder per dated run: its configs and its runner
  0917_final/ THE FINAL RUN: A, B, T x three models on prompt v4
              -> mnt/tool/{a,b,t}_0917_final_{30b,qwen36,qwen38}; make_configs.py writes the
              nine YAMLs; run.sh (one config), run_model.sh <tag> (one model's A, B, T),
              run_all.sh (preflight + the three models one after another + compare_models.py),
              preflight.sh
  0917_ui/    the final site (build after the run) -> mnt/tool/ui_0917
```

Every module takes `--config <yaml>`; relative paths in a config resolve
under `THESIS_MNT` (default: `<repo>/mnt`). Runners take the config path
and nothing else.

## Current run

The frozen selections (done locally on 2026-09-17, manifests under
`mnt/tool/sel_0917/`; rerun only with `--force` and a reason):

```bash
python3 -m src.tool.pipeline.select_pairs --config src/tool/runs/0917_final/0917_a_30b.yaml  # A, seed 20260917
python3 -m src.tool.pipeline.select_pairs --config src/tool/runs/0917_final/0917_b_30b.yaml  # B, first 100 per type
python3 -m src.tool.pipeline.select_pairs --config src/tool/runs/0917_final/0917_t_30b.yaml  # T, alignment record
```

The run, prompt v4, three models:

```bash
export PYTHON=/path/to/env/bin/python                      # transformers, vllm, openai, spacy
python src/tool/scripts/check_v4_fixtures.py             # code checks, no data
bash src/tool/runs/0917_final/preflight.sh               # configs, manifests, request volume, port 8000
bash src/tool/runs/0917_final/run_all.sh                 # one card: 30b, qwen36, qwen38 in turn, each A, B, T
bash src/tool/runs/0917_final/run_model.sh qwen38        # one model's A, B, T
bash src/tool/runs/0917_final/run.sh src/tool/runs/0917_final/0917_t_30b.yaml   # one config
```

`SKIP_STEP1=1`, `SKIP_STEP3=1` reuse existing outputs; `DRY_RUN=1`
fabricates answers without a server. Generation appends every answer to
`<output>.partial.jsonl`, so a rerun resumes. Legal-BERT vectors are cached
in `mnt/tool/embeddings/` keyed by sentence text. After the run,
`compare_models.py` writes `mnt/tool/final_0917/comparison.md`.

The site (after the run):

```bash
bash src/tool/runs/0917_ui/run.sh
python3 -m http.server -d mnt/tool/ui_0917 8080   # or double-click index.html
cd mnt/tool/ui_0917/data && node ../cosine_bins.js a   # a, b, t, a_qwen36, ...
```

## Datasets

| dataset | selection (frozen manifest under `mnt/tool/sel_0917/`) | article pairs | generation items |
|---|---|---:|---:|
| A | seed 20260917: 100 pairs per type sampled without replacement from every cross-treaty pair of the five generic types among treaties with party code CAN (300 to 6,000 chars), and 100 pairs from every pair of the 129 NLS clauses that resolve to a BIT; eligible pairs sorted by (type, article id A, article id B) before drawing | 600 | 1,698 |
| B | five generic types corpus-wide; first 100 ranked pairs per type of the 2026-09-08 ranking (edit density + keyword disagreement, at most 5 per treaty); | 500 | 2,920 |
| T | five whole Canadian treaty pairs, articles aligned by shared L2 label or equal title; reuses the same model's A and B answers | 135 | 418 |

Outputs: `mnt/tool/{a,b,t}_0917_final_{30b,qwen36,qwen38}/`.
Counts of the final run are in `mnt/tool/final_0917/comparison.md`.

Five generic types: Expropriation, Transfers, National Treatment,
Most-Favoured-Nation Treatment, General Exception Clause. Articles carrying
two labels (35 Canadian NT/MFN articles) are generated once per type; the unit
of generation is (sentence pair, clause type).

Each output folder holds `sentence_pairs.json`, `pair_differences_<model>.json`
plus its `.partial.jsonl` checkpoint, `keyword_recovery.json`,
`tables/{dataset_statistics,keyword_recovery,span_validation,grounding,contrast_kinds}.{csv,md}`,
`manifest.json`, `run.log`, `timing.tsv`; A also has `nls_package.json`.

Generation output per item (schema `generation_v4`): `same_meaning`,
`contrast_spans[]` (paired quotes, `kind: meaning | stylistic`, one side may
be empty), `explanation`, `grounding {a: [quotes], b: [quotes], status,
grounded}` (independent quote lists, either may be empty, not paired across
sides; `grounded` = some quote on either side passes), `consistency` flags.
Every quote carries `char_start/char_end`, `verbatim`, `non_degenerate`,
`passes`. Rule: `same_meaning` is false iff some contrast has kind `meaning`.

Colouring in the site: every displayed matched sentence starts grey; with
`same_meaning: true` the tokens that differ by exact string comparison turn
green; contrast quotes that pass the checks paint green (stylistic) or orange
(meaning) over that, orange winning where they overlap. Grey that remains
means "no difference flagged", not equal text. String-equal sentences carry
the `=` marker. Grounding quotes are dashed underlines in the detail sheet,
one per quote. A different-meaning pair with no passing contrast quote and no
passing grounding quote is shown as plain text (not comparable).

## Deviations from Xiang et al., recorded

- Symmetric segmentation: both sides split on periods.
- First-word bug: the leading token is stripped only when it looks like an
  enumeration marker with a bracket or trailing period.
- Whole-word keyword matching (`health` no longer fires inside `healthcare`).
- `absent` (neither sentence tagged) is distinct from `disjoint` (both tagged,
  no overlap).
- Level-3 tags are withheld from the prompt.

## History

Only the final run (prompt v4, 2026-09-17) is in this repository. The
earlier prompt v2/v3 runs, their configs and their outputs are not included.
