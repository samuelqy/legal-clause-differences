**Experiment 2: grounding lists (prompt v4), by clause type**

| clause type | parsed outputs | empty | valid | partial | invalid | grounded | grounded % | empty list A | empty list B | both empty | quotes A | quotes B | quotes | verbatim | verbatim % | non-degenerate | non-degenerate % | all checks | all checks % |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Expropriation | 252 | 0 | 195 | 38 | 19 | 233 | 92.5 | 0 | 3 | 0 | 460 | 445 | 905 | 853 | 94.3 | 859 | 94.9 | 810 | 89.5 |
| Transfers | 377 | 0 | 254 | 76 | 47 | 330 | 87.5 | 2 | 3 | 0 | 817 | 782 | 1,599 | 1,491 | 93.2 | 1,465 | 91.6 | 1,377 | 86.1 |
| National Treatment | 146 | 0 | 100 | 26 | 20 | 126 | 86.3 | 2 | 1 | 0 | 246 | 214 | 460 | 428 | 93.0 | 404 | 87.8 | 385 | 83.7 |
| Most-Favoured-Nation Treatment | 190 | 0 | 124 | 40 | 26 | 164 | 86.3 | 1 | 0 | 0 | 315 | 282 | 597 | 536 | 89.8 | 522 | 87.4 | 475 | 79.6 |
| General Exception Clause | 451 | 1 | 200 | 140 | 110 | 340 | 75.4 | 1 | 1 | 1 | 965 | 922 | 1,887 | 1,669 | 88.4 | 1,604 | 85.0 | 1,417 | 75.1 |
| Non-lowering of Standards (NLS) | 282 | 0 | 186 | 48 | 48 | 234 | 83.0 | 1 | 1 | 0 | 456 | 431 | 887 | 850 | 95.8 | 752 | 84.8 | 720 | 81.2 |
| all | 1,698 | 1 | 1,059 | 368 | 270 | 1,427 | 84.0 | 7 | 9 | 1 | 3,259 | 3,076 | 6,335 | 5,827 | 92.0 | 5,606 | 88.5 | 5,184 | 81.8 |

Note: Output columns are over parsed outputs: 'empty' = both lists empty, 'valid' = every quote passes, 'partial' = some pass, 'invalid' = none passes; 'grounded' = valid or partial. Quote columns are over non-empty grounding quotes on either side. Quotes are not paired across sides.
