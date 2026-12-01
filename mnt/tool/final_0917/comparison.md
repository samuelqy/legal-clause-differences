# Final run (0917_final): three models on prompt v4

Every number is read from the run's own `manifest.json`, `tables/*.csv` and `timing.tsv`; nothing is recomputed. Keyword recovery rows are by the model's own verdict, so the two models' rows are not the same input subset. Dry runs are marked. Percentages: keyword rows over evaluable pairs; quote rows over non-empty quotes; grounded and flag rows over parsed outputs.

## A: Canadian pool + NLS, seeded sample

| | Qwen3-30B-A3B-Instruct-2507 | Qwen3.6-35B-A3B | Qwen3.8-27B |
|---|---:|---:|---:|
| Status | ok, v4_0917 | ok, v4_0917 | ok, v4_0917 |
| Article pairs | 600 | 600 | 600 |
| Matched sentence pairs | 2,192 | 2,192 | 2,192 |
| Generation items | 1,698 | 1,698 | 1,698 |
| Parsed outputs | 1,698 | 1,677 | 1,698 |
| Parse errors | 0 | 21 | 0 |
| Verdict same meaning | 330 | 377 | 390 |
| Verdict different meaning | 1,368 | 1,300 | 1,308 |
| Contrast groups | 3,658 | 4,538 | 4,210 |
|   stylistic in same-meaning | 559 | 909 | 821 |
|   meaning in same-meaning (flag) | 3 | 4 | 0 |
|   stylistic in different-meaning | 417 | 655 | 662 |
|   meaning in different-meaning | 2,677 | 2,928 | 2,727 |
| Keyword recovery, different row: eligible | 428 | 422 | 422 |
|   any keyword | 68.7% | 60.0% | 59.7% |
|   all keywords | 49.5% | 39.6% | 40.5% |
| Keyword recovery, same row: eligible | 36 | 40 | 42 |
|   any keyword | 83.3% | 70.0% | 59.5% |
|   all keywords | 80.6% | 62.5% | 59.5% |
| Contrast quotes | 6,066 | 7,770 | 7,706 |
|   verbatim | 92.1% | 94.7% | 97.3% |
|   all checks | 79.0% | 88.0% | 94.0% |
|   groups valid / absence / invalid | 1,993 / 558 / 1,107 | 2,825 / 974 / 739 | 3,176 / 663 / 371 |
| Grounded outputs | 1,427 | 1,640 | 1,696 |
|   grounded % | 84.0% | 97.8% | 99.9% |
|   both lists empty | 1 | 0 | 0 |
|   partial | 368 | 210 | 76 |
|   invalid | 270 | 37 | 2 |
|   empty list A / B | 7 / 9 | 8 / 12 | 3 / 9 |
| Grounding quotes (A + B) | 6,335 | 7,788 | 7,793 |
|   all checks | 81.8% | 94.9% | 98.9% |
| Flags: different without meaning kind | 3 | 7 | 0 |
| Flags: same with meaning kind | 2 | 4 | 0 |
| Flags: kind missing | 2 | 42 | 0 |
| Flags: grounding malformed | 0 | 0 | 0 |
| Flags: meaning contrast not named in explanation | 59 | 63 | 53 |
|   stylistic contrast not named (not a flag) | 94 | 414 | 291 |
| Flags: any (outputs) | 43 | 72 | 50 |
|   any % | 2.5% | 4.3% | 2.9% |
| Generation wall clock (s) | 407 | 433 | 695 |
|   calls / s | 4.2 | 3.9 | 2.4 |


## B: corpus-wide ranked, 500 pairs

| | Qwen3-30B-A3B-Instruct-2507 | Qwen3.6-35B-A3B | Qwen3.8-27B |
|---|---:|---:|---:|
| Status | ok, v4_0917 | ok, v4_0917 | ok, v4_0917 |
| Article pairs | 500 | 500 | 500 |
| Matched sentence pairs | 3,143 | 3,143 | 3,143 |
| Generation items | 2,920 | 2,920 | 2,920 |
| Parsed outputs | 2,916 | 2,915 | 2,917 |
| Parse errors | 4 | 5 | 3 |
| Verdict same meaning | 46 | 54 | 54 |
| Verdict different meaning | 2,870 | 2,861 | 2,863 |
| Contrast groups | 6,388 | 7,281 | 6,531 |
|   stylistic in same-meaning | 114 | 195 | 150 |
|   meaning in same-meaning (flag) | 0 | 2 | 0 |
|   stylistic in different-meaning | 238 | 774 | 494 |
|   meaning in different-meaning | 6,024 | 6,275 | 5,887 |
| Keyword recovery, different row: eligible | 2,370 | 2,357 | 2,364 |
|   any keyword | 82.2% | 76.0% | 71.7% |
|   all keywords | 60.6% | 52.9% | 48.5% |
| Keyword recovery, same row: eligible | 7 | 18 | 12 |
|   any keyword | 85.7% | 77.8% | 91.7% |
|   all keywords | 71.4% | 61.1% | 83.3% |
| Contrast quotes | 8,920 | 11,691 | 11,213 |
|   verbatim | 92.2% | 94.6% | 95.7% |
|   all checks | 54.0% | 73.6% | 84.7% |
|   groups valid / absence / invalid | 1,614 / 1,192 / 3,582 | 3,185 / 1,812 / 2,284 | 3,597 / 1,737 / 1,197 |
| Grounded outputs | 1,869 | 2,772 | 2,911 |
|   grounded % | 64.1% | 95.1% | 99.8% |
|   both lists empty | 0 | 0 | 2 |
|   partial | 874 | 590 | 200 |
|   invalid | 1,047 | 143 | 4 |
|   empty list A / B | 0 / 2 | 1 / 6 | 3 / 5 |
| Grounding quotes (A + B) | 9,881 | 12,522 | 12,292 |
|   all checks | 67.8% | 91.8% | 98.0% |
| Flags: different without meaning kind | 5 | 3 | 0 |
| Flags: same with meaning kind | 0 | 2 | 0 |
| Flags: kind missing | 12 | 35 | 0 |
| Flags: grounding malformed | 0 | 0 | 2 |
| Flags: meaning contrast not named in explanation | 109 | 124 | 117 |
|   stylistic contrast not named (not a flag) | 33 | 393 | 178 |
| Flags: any (outputs) | 75 | 120 | 98 |
|   any % | 2.6% | 4.1% | 3.4% |
| Generation wall clock (s) | 741 | 773 | 1,181 |
|   calls / s | 3.9 | 3.8 | 2.5 |


## T: five treaty pairs

| | Qwen3-30B-A3B-Instruct-2507 | Qwen3.6-35B-A3B | Qwen3.8-27B |
|---|---:|---:|---:|
| Status | ok, v4_0917 | ok, v4_0917 | ok, v4_0917 |
| Article pairs | 135 | 135 | 135 |
| Matched sentence pairs | 424 | 424 | 424 |
| Generation items | 418 | 418 | 418 |
| Parsed outputs | 407 | 407 | 416 |
| Parse errors | 11 | 11 | 2 |
| Verdict same meaning | 85 | 101 | 95 |
| Verdict different meaning | 322 | 306 | 321 |
| Contrast groups | 848 | 1,000 | 977 |
|   stylistic in same-meaning | 129 | 187 | 168 |
|   meaning in same-meaning (flag) | 1 | 0 | 0 |
|   stylistic in different-meaning | 94 | 183 | 185 |
|   meaning in different-meaning | 624 | 630 | 623 |
| Keyword recovery, different row: eligible | 23 | 22 | 23 |
|   any keyword | 73.9% | 81.8% | 82.6% |
|   all keywords | 56.5% | 59.1% | 52.2% |
| Keyword recovery, same row: eligible | 1 | 2 | 1 |
|   any keyword | 100.0% | 50.0% | 100.0% |
|   all keywords | 100.0% | 50.0% | 100.0% |
| Contrast quotes | 1,352 | 1,692 | 1,774 |
|   verbatim | 92.3% | 94.9% | 96.7% |
|   all checks | 76.5% | 85.0% | 91.7% |
|   groups valid / absence / invalid | 419 / 148 / 281 | 611 / 182 / 207 | 708 / 162 / 107 |
| Grounded outputs | 333 | 390 | 415 |
|   grounded % | 81.8% | 95.8% | 99.8% |
|   both lists empty | 0 | 0 | 1 |
|   partial | 88 | 64 | 24 |
|   invalid | 74 | 17 | 0 |
|   empty list A / B | 2 / 7 | 4 / 5 | 2 / 2 |
| Grounding quotes (A + B) | 1,434 | 1,659 | 1,783 |
|   all checks | 80.6% | 92.9% | 98.5% |
| Flags: different without meaning kind | 0 | 1 | 0 |
| Flags: same with meaning kind | 1 | 0 | 0 |
| Flags: kind missing | 0 | 0 | 1 |
| Flags: grounding malformed | 0 | 0 | 0 |
| Flags: meaning contrast not named in explanation | 10 | 5 | 15 |
|   stylistic contrast not named (not a flag) | 15 | 76 | 65 |
| Flags: any (outputs) | 8 | 6 | 12 |
|   any % | 2.0% | 1.5% | 2.9% |
| Generation wall clock (s) | 103 | 104 | 170 |
|   calls / s | 4.1 | 4.0 | 2.5 |


## Failures (parse errors)

- A / Qwen3.6-35B-A3B: 21 parse errors
  - `8671c9a56c867ac4` (Expropriation), 1339 chars: malformed JSON (complete braces)
  - `90a4660dd78db78c` (Expropriation), 1134 chars: malformed JSON (complete braces)
  - `0ffd1e215d5f12e2` (Transfers), 1165 chars: malformed JSON (complete braces)
  - `25b49f71bb5fc637` (Transfers), 1265 chars: malformed JSON (complete braces)
  - `f0723ccee1d472f5` (National Treatment), 2062 chars: malformed JSON (complete braces)
  - `1af1ac6e0618e510` (National Treatment), 5601 chars: truncated (no closing brace; likely max_tokens=1200)
  - `8fe59f9d35dc8479` (National Treatment), 5575 chars: truncated (no closing brace; likely max_tokens=1200)
  - `d3a97a376b339cf9` (General Exception Clause), 1793 chars: malformed JSON (complete braces)
  - `f6981c7dc2085e46` (General Exception Clause), 3206 chars: malformed JSON (complete braces)
  - `e554109474cbbad3` (General Exception Clause), 2773 chars: malformed JSON (complete braces)
  - `e4a0f56daf76dea7` (General Exception Clause), 2168 chars: malformed JSON (complete braces)
  - `529abb1411f0ec9c` (General Exception Clause), 3047 chars: malformed JSON (complete braces)
  - `e5f61865cff68d33` (General Exception Clause), 2458 chars: malformed JSON (complete braces)
  - `62c8cfb5eb92a7f9` (General Exception Clause), 2785 chars: malformed JSON (complete braces)
  - `ba53fbb843161fca` (General Exception Clause), 2875 chars: malformed JSON (complete braces)
  - `21f1616cdb78112d` (General Exception Clause), 2383 chars: malformed JSON (complete braces)
  - `2e5f4dd314971761` (General Exception Clause), 1861 chars: malformed JSON (complete braces)
  - `72e8f2248066d276` (General Exception Clause), 1300 chars: malformed JSON (complete braces)
  - `0aa2c5084a092914` (General Exception Clause), 1246 chars: malformed JSON (complete braces)
  - `a36f267af2dba451` (General Exception Clause), 1251 chars: malformed JSON (complete braces)
  - `26047963b06f7773` (Non-lowering of Standards (NLS)), 737 chars: malformed JSON (complete braces)
- B / Qwen3-30B-A3B-Instruct-2507: 4 parse errors
  - `d6e4f7efb9bb5dc2` (Transfers), 5716 chars: truncated (no closing brace; likely max_tokens=1200)
  - `f076e98571737b77` (Transfers), 5744 chars: truncated (no closing brace; likely max_tokens=1200)
  - `64a71f395abb1f04` (General Exception Clause), 5845 chars: truncated (no closing brace; likely max_tokens=1200)
  - `32d9fe6eea13dbb2` (General Exception Clause), 5848 chars: truncated (no closing brace; likely max_tokens=1200)
- B / Qwen3.6-35B-A3B: 5 parse errors
  - `f25e86c8fbd7e305` (National Treatment), 1933 chars: malformed JSON (complete braces)
  - `237cef83dde95490` (National Treatment), 2252 chars: malformed JSON (complete braces)
  - `0bb10409cb16db76` (Most-Favoured-Nation Treatment), 1971 chars: malformed JSON (complete braces)
  - `a7a76d5b2a9919a8` (Most-Favoured-Nation Treatment), 1389 chars: malformed JSON (complete braces)
  - `ec96c5d5d290e636` (General Exception Clause), 2615 chars: malformed JSON (complete braces)
- B / Qwen3.8-27B: 3 parse errors
  - `5859d3982d07008b` (Expropriation), 1496 chars: malformed JSON (complete braces)
  - `d2c1d3af05e1835f` (Expropriation), 1477 chars: malformed JSON (complete braces)
  - `ba5388a415fecf13` (Transfers), 1108 chars: malformed JSON (complete braces)
- T / Qwen3-30B-A3B-Instruct-2507: 11 parse errors
  - `20529bf805b7855d` (Definition), 5697 chars: truncated (no closing brace; likely max_tokens=1200)
  - `86b8e789694006e8` (Performance requirements), 1119 chars: malformed JSON (complete braces)
  - `0ad223e8cbaa3545` (General ISDS Clause), 1942 chars: malformed JSON (complete braces)
  - `376e9f819a267133` (Conditions for Submitting Claims), 5733 chars: truncated (no closing brace; likely max_tokens=1200)
  - `c444607ff0ccca66` (Conditions for Submitting Claims), 5465 chars: truncated (no closing brace; likely max_tokens=1200)
  - `88d30ebbd0f3618f` (Definition), 5562 chars: truncated (no closing brace; likely max_tokens=1200)
  - `e75e3bda5beefacd` (Definition), 5342 chars: truncated (no closing brace; likely max_tokens=1200)
  - `e0ceda9958090cd9` (Definition), 5501 chars: truncated (no closing brace; likely max_tokens=1200)
  - `cd8ab634f3bfb411` (Performance requirements), 4877 chars: truncated (no closing brace; likely max_tokens=1200)
  - `4b3412ef02585d24` (Conditions for Submitting Claims), 5650 chars: truncated (no closing brace; likely max_tokens=1200)
  - `e76dc9cde8e8b66b` (Conditions for Submitting Claims), 5671 chars: truncated (no closing brace; likely max_tokens=1200)
- T / Qwen3.6-35B-A3B: 11 parse errors
  - `3a09b13c7b93ee69` (Definition), 5587 chars: truncated (no closing brace; likely max_tokens=1200)
  - `f6981c7dc2085e46` (General Exception Clause), 3206 chars: malformed JSON (complete braces)
  - `a1f88942e46a8244` (Transparency), 922 chars: malformed JSON (complete braces)
  - `376e9f819a267133` (Conditions for Submitting Claims), 5107 chars: truncated (no closing brace; likely max_tokens=1200)
  - `88d30ebbd0f3618f` (Definition), 4743 chars: truncated (no closing brace; likely max_tokens=1200)
  - `e75e3bda5beefacd` (Definition), 4339 chars: truncated (no closing brace; likely max_tokens=1200)
  - `e0ceda9958090cd9` (Definition), 4340 chars: truncated (no closing brace; likely max_tokens=1200)
  - `08a708ed1b1a9f1f` (Performance requirements), 3435 chars: truncated (no closing brace; likely max_tokens=1200)
  - `cd8ab634f3bfb411` (Performance requirements), 4724 chars: truncated (no closing brace; likely max_tokens=1200)
  - `e5a298376ea1517c` (Conditions for Submitting Claims), 3278 chars: malformed JSON (complete braces)
  - `07899d348bacaab4` (Political Subdivisions), 1604 chars: malformed JSON (complete braces)
- T / Qwen3.8-27B: 2 parse errors
  - `88d30ebbd0f3618f` (Definition), 4510 chars: truncated (no closing brace; likely max_tokens=1200)
  - `e75e3bda5beefacd` (Definition), 4931 chars: truncated (no closing brace; likely max_tokens=1200)
