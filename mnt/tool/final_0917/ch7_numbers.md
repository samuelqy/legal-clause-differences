# Chapter 7 numbers, final run (0917_final, prompt v4_0917)

Built from `mnt/tool/{a,b,t}_0917_final_{30b,qwen36,qwen38}/tables/*.csv`, `manifest.json` and `timing.tsv` on 2026-09-17. Same layout as the tables of `7-tool.tex`, one column per model where the value depends on the model. Percentages: keyword rows over eligible pairs (no eligible output failed to parse in any run), quote rows over non-empty quotes, output-level flags over parsed outputs, pair-level flags over contrast groups.

Models: 30b = Qwen3-30B-A3B-Instruct-2507; qwen36 = Qwen3.6-35B-A3B (thinking off); qwen38 = Qwen3.8-27B (thinking off). temperature 0, max_tokens 1200, one vLLM server per model.

## Table tool-datasets (pools; model-independent rows, then parsed/failures per model)

| | A | B | T |
|---|---:|---:|---:|
| Clause types | 6 | 5 | 38 |
| Treaties | 121 | 385 | 10 |
| Articles | 310 | 421 | 204 |
| Article pairs | 600 | 500 | 135 |
| Sentences | 1,686 | 2,767 | 1,162 |
| Identical sentence pairs | 277 | 0 | 109 |
| Matched sentence pairs | 2,192 | 3,143 | 424 |
| of which near-identical | 55 | 0 | 13 |
| Sentences without counterpart | 1,755 | 8 | 401 |
| Unique matched pairs | 1,656 | 2,920 | 412 |
| Generation items | 1,698 | 2,920 | 418 |
| Parsed outputs, 30b | 1,698 | 2,916 | 407 |
| Parsed outputs, qwen36 | 1,677 | 2,915 | 407 |
| Parsed outputs, qwen38 | 1,698 | 2,917 | 416 |
| Parse failures, 30b | 0 | 4 | 11 |
| Parse failures, qwen36 | 21 | 5 | 11 |
| Parse failures, qwen38 | 0 | 3 | 2 |

Multi-label articles (NT and MFN, counted under each type): A 34, B 18, T 4. Unique sentence pairs generated once per type: A 42, T 6, B 0. T treaties = 10 (five pairs).

## Table tool-outputs (verdicts and contrast groups by verdict and kind)

| | A 30b | A qwen36 | A qwen38 | B 30b | B qwen36 | B qwen38 | T 30b | T qwen36 | T qwen38 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Parsed outputs | 1,698 | 1,677 | 1,698 | 2,916 | 2,915 | 2,917 | 407 | 407 | 416 |
| verdict same meaning | 330 | 377 | 390 | 46 | 54 | 54 | 85 | 101 | 95 |
| verdict different meaning | 1,368 | 1,300 | 1,308 | 2,870 | 2,861 | 2,863 | 322 | 306 | 321 |
| Contrast groups | 3,658 | 4,538 | 4,210 | 6,388 | 7,281 | 6,531 | 848 | 1,000 | 977 |
| stylistic, in same-meaning verdicts | 559 | 909 | 821 | 114 | 195 | 150 | 129 | 187 | 168 |
| meaning, in same-meaning verdicts | 3 | 4 | 0 | 0 | 2 | 0 | 1 | 0 | 0 |
| stylistic, in different-meaning verdicts | 417 | 655 | 662 | 238 | 774 | 494 | 94 | 183 | 185 |
| meaning, in different-meaning verdicts | 2,677 | 2,928 | 2,727 | 6,024 | 6,275 | 5,887 | 624 | 630 | 623 |
| kind missing | 2 | 42 | 0 | 12 | 35 | 0 | 0 | 0 | 1 |

## Table tool-keyword-recovery (pool x verdict x model)

| Pool | Verdict | Model | Pairs | Any keyword | All keywords | Keywords | Found |
|---|---|---|---:|---:|---:|---:|---:|
| A | different | 30b | 428 | 68.7% | 49.5% | 716 | 54.7% |
| A | different | qwen36 | 422 | 60.0% | 39.6% | 706 | 47.0% |
| A | different | qwen38 | 422 | 59.7% | 40.5% | 711 | 46.7% |
| A | same | 30b | 36 | 83.3% | 80.6% | 37 | 81.1% |
| A | same | qwen36 | 40 | 70.0% | 62.5% | 45 | 66.7% |
| A | same | qwen38 | 42 | 59.5% | 59.5% | 42 | 59.5% |
| B | different | 30b | 2,370 | 82.2% | 60.6% | 4,108 | 68.1% |
| B | different | qwen36 | 2,357 | 76.0% | 52.9% | 4,087 | 62.1% |
| B | different | qwen38 | 2,364 | 71.7% | 48.5% | 4,093 | 57.4% |
| B | same | 30b | 7 | 85.7% | 71.4% | 11 | 72.7% |
| B | same | qwen36 | 18 | 77.8% | 61.1% | 28 | 67.9% |
| B | same | qwen38 | 12 | 91.7% | 83.3% | 20 | 85.0% |
| T | different | 30b | 23 | 73.9% | 56.5% | 43 | 58.1% |
| T | different | qwen36 | 22 | 81.8% | 59.1% | 41 | 61.0% |
| T | different | qwen38 | 23 | 82.6% | 52.2% | 43 | 60.5% |
| T | same | 30b | 1 | 100.0% | 100.0% | 1 | 100.0% |
| T | same | qwen36 | 2 | 50.0% | 50.0% | 3 | 33.3% |
| T | same | qwen38 | 1 | 100.0% | 100.0% | 1 | 100.0% |

Per-type any-keyword, different-meaning row (A and B):

| type | A 30b | A qwen36 | A qwen38 | B 30b | B qwen36 | B qwen38 |
|---|---:|---:|---:|---:|---:|---:|
| Expropriation | 70.5% (132) | 57.1% (126) | 58.6% (128) | 90.3% (906) | 88.5% (904) | 85.8% (902) |
| Transfers | 77.2% (145) | 65.3% (144) | 73.9% (142) | 87.3% (628) | 86.4% (626) | 80.5% (625) |
| National Treatment | 60.9% (46) | 41.3% (46) | 30.4% (46) | 65.2% (397) | 47.3% (391) | 45.5% (398) |
| Most-Favoured-Nation Treatment | 58.1% (105) | 64.2% (106) | 54.7% (106) | 73.3% (439) | 61.0% (436) | 54.2% (439) |

## Table tool-span-validation, contrast quotes (pool x model)

| Pool | Model | Groups | Valid | Allowed absence | Invalid | Quotes | Verbatim | Non-degenerate | Both checks |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 30b | 3,658 | 1,993 | 558 | 1,107 | 6,066 | 92.1% | 85.1% | 79.0% |
| A | qwen36 | 4,538 | 2,825 | 974 | 739 | 7,770 | 94.7% | 92.3% | 88.0% |
| A | qwen38 | 4,210 | 3,176 | 663 | 371 | 7,706 | 97.3% | 96.5% | 94.0% |
| B | 30b | 6,388 | 1,614 | 1,192 | 3,582 | 8,920 | 92.2% | 58.5% | 54.0% |
| B | qwen36 | 7,281 | 3,185 | 1,812 | 2,284 | 11,691 | 94.6% | 77.6% | 73.6% |
| B | qwen38 | 6,531 | 3,597 | 1,737 | 1,197 | 11,213 | 95.7% | 88.4% | 84.7% |
| T | 30b | 848 | 419 | 148 | 281 | 1,352 | 92.3% | 82.2% | 76.5% |
| T | qwen36 | 1,000 | 611 | 182 | 207 | 1,692 | 94.9% | 88.9% | 85.0% |
| T | qwen38 | 977 | 708 | 162 | 107 | 1,774 | 96.7% | 94.5% | 91.7% |

## Table tool-span-validation, grounding lists (pool x model)

| Pool | Model | Parsed outputs | Valid | Partial | Invalid | Both lists empty | Grounded | Grounded % | Quotes | Verbatim | Non-degenerate | Both checks |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 30b | 1,698 | 1,059 | 368 | 270 | 1 | 1,427 | 84.0% | 6,335 | 92.0% | 88.5% | 81.8% |
| A | qwen36 | 1,677 | 1,430 | 210 | 37 | 0 | 1,640 | 97.8% | 7,788 | 96.3% | 98.6% | 94.9% |
| A | qwen38 | 1,698 | 1,620 | 76 | 2 | 0 | 1,696 | 99.9% | 7,793 | 99.2% | 99.7% | 98.9% |
| B | 30b | 2,916 | 995 | 874 | 1,047 | 0 | 1,869 | 64.1% | 9,881 | 93.6% | 72.4% | 67.8% |
| B | qwen36 | 2,915 | 2,182 | 590 | 143 | 0 | 2,772 | 95.1% | 12,522 | 95.5% | 96.2% | 91.8% |
| B | qwen38 | 2,917 | 2,711 | 200 | 4 | 2 | 2,911 | 99.8% | 12,292 | 98.3% | 99.7% | 98.0% |
| T | 30b | 407 | 245 | 88 | 74 | 0 | 333 | 81.8% | 1,434 | 93.1% | 86.2% | 80.6% |
| T | qwen36 | 407 | 326 | 64 | 17 | 0 | 390 | 95.8% | 1,659 | 96.0% | 96.9% | 92.9% |
| T | qwen38 | 416 | 391 | 24 | 0 | 1 | 415 | 99.8% | 1,783 | 98.9% | 99.6% | 98.5% |

Weakest and strongest types, contrast quotes both-checks % (per pool, per model):

- A 30b: lowest General Exception Clause 71.7% (1634 quotes); highest Expropriation 87.2% (types with at least 100 quotes)
- A qwen36: lowest General Exception Clause 82.4% (2051 quotes); highest Expropriation 96.3% (types with at least 100 quotes)
- A qwen38: lowest Most-Favoured-Nation Treatment 88.5% (694 quotes); highest Expropriation 97.1% (types with at least 100 quotes)
- B 30b: lowest National Treatment 49.8% (1118 quotes); highest Transfers 58.9% (types with at least 100 quotes)
- B qwen36: lowest General Exception Clause 64.7% (2101 quotes); highest National Treatment 79.3% (types with at least 100 quotes)
- B qwen38: lowest General Exception Clause 82.5% (2115 quotes); highest National Treatment 86.6% (types with at least 100 quotes)
- T 30b: lowest Conditions for Submitting Claims 54.8% (188 quotes); highest State-to-state Arbitration 86.9% (types with at least 100 quotes)
- T qwen36: lowest Conditions for Submitting Claims 69.0% (229 quotes); highest Transfers 90.7% (types with at least 100 quotes)
- T qwen38: lowest Conditions for Submitting Claims 78.4% (231 quotes); highest State-to-state Arbitration 95.9% (types with at least 100 quotes)

## Table tool-consistency-flags (n and % per pool x model)

| Flag | Level | A 30b | A qwen36 | A qwen38 | B 30b | B qwen36 | B qwen38 | T 30b | T qwen36 | T qwen38 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Different-meaning verdict without a meaning contrast | output | 3 (0.18) | 7 (0.42) | 0 (0.00) | 5 (0.17) | 3 (0.10) | 0 (0.00) | 0 (0.00) | 1 (0.25) | 0 (0.00) |
| Same-meaning verdict with a meaning contrast | output | 2 (0.12) | 4 (0.24) | 0 (0.00) | 0 (0.00) | 2 (0.07) | 0 (0.00) | 1 (0.25) | 0 (0.00) | 0 (0.00) |
| Contrast group with no kind | pair | 2 (0.05) | 42 (0.93) | 0 (0.00) | 12 (0.19) | 35 (0.48) | 0 (0.00) | 0 (0.00) | 0 (0.00) | 1 (0.10) |
| Meaning group not named in explanation (flag; % of meaning groups) | pair | 59 (2.20) | 63 (2.15) | 53 (1.94) | 109 (1.81) | 124 (1.98) | 117 (1.99) | 10 (1.60) | 5 (0.79) | 15 (2.41) |
| Stylistic group not named (no flag; % of stylistic groups) | pair | 94 (9.63) | 414 (26.47) | 291 (19.62) | 33 (9.38) | 393 (40.56) | 178 (27.64) | 15 (6.73) | 76 (20.54) | 65 (18.41) |
| Grounding malformed | output | 0 (0.00) | 0 (0.00) | 0 (0.00) | 0 (0.00) | 0 (0.00) | 2 (0.07) | 0 (0.00) | 0 (0.00) | 0 (0.00) |
| Any flag | output | 43 (2.53) | 72 (4.29) | 50 (2.94) | 75 (2.57) | 120 (4.12) | 98 (3.36) | 8 (1.97) | 6 (1.47) | 12 (2.88) |

Flag redefined 2026-09-17 (after the run, outputs re-validated from the checkpoints, no regeneration): "not named" now counts meaning groups only. Under the old definition (all groups) any-flag was 6.3 / 19.5 / 13.9 (A), 3.5 / 12.9 / 7.7 (B), 4.2 / 12.5 / 13.9 (T): the spread came entirely from stylistic groups that Qwen3.6 and Qwen3.8 cover collectively ("the remaining differences are stylistic") while Qwen3-30B writes longer explanations (84 vs 60 words in A) with longer quotes (18 vs 10 words) that repeat the group's words. Meaning groups are named about 98% of the time by every model.

## Generation time (wall clock, generation stage only)

| Pool | 30b | qwen36 | qwen38 |
|---|---:|---:|---:|
| A | 407 s (6.8 min), 4.2 items/s | 433 s (7.2 min), 3.9 items/s | 695 s (11.6 min), 2.4 items/s |
| B | 741 s (12.3 min), 3.9 items/s | 773 s (12.9 min), 3.8 items/s | 1181 s (19.7 min), 2.5 items/s |
| T | 103 s (1.7 min), 4.1 items/s | 104 s (1.7 min), 4.0 items/s | 170 s (2.8 min), 2.5 items/s |

T reuses the same model's A and B answers for repeated sentence pairs; its time covers the new items only.

## Parse failures

- A 30b: 0
- A qwen36: 21
- A qwen38: 0
- B 30b: 4
- B qwen36: 5
- B qwen38: 3
- T 30b: 11
- T qwen36: 11
- T qwen38: 2

Causes (from `final_0917/comparison.md`): truncation at max_tokens 1200 on long Definition / Conditions for Submitting Claims / Transfers / General Exception sentences (30b: 4 of 4 in B, 9 of 11 in T; qwen36: 7 of 11 in T; qwen38: 2 of 2 in T), the rest malformed JSON with complete braces (all 21 of qwen36 on A).
