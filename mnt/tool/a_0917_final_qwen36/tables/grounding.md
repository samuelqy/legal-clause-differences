**Experiment 2: grounding lists (prompt v4), by clause type**

| clause type | parsed outputs | empty | valid | partial | invalid | grounded | grounded % | empty list A | empty list B | both empty | quotes A | quotes B | quotes | verbatim | verbatim % | non-degenerate | non-degenerate % | all checks | all checks % |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Expropriation | 250 | 0 | 236 | 12 | 2 | 248 | 99.2 | 2 | 3 | 0 | 555 | 556 | 1,111 | 1,097 | 98.7 | 1,106 | 99.5 | 1,092 | 98.3 |
| Transfers | 375 | 0 | 313 | 56 | 6 | 369 | 98.4 | 3 | 3 | 0 | 960 | 998 | 1,958 | 1,886 | 96.3 | 1,937 | 98.9 | 1,865 | 95.3 |
| National Treatment | 143 | 0 | 131 | 9 | 3 | 140 | 97.9 | 1 | 0 | 0 | 282 | 297 | 579 | 561 | 96.9 | 575 | 99.3 | 557 | 96.2 |
| Most-Favoured-Nation Treatment | 190 | 0 | 158 | 26 | 6 | 184 | 96.8 | 2 | 0 | 0 | 373 | 378 | 751 | 716 | 95.3 | 743 | 98.9 | 709 | 94.4 |
| General Exception Clause | 438 | 0 | 345 | 79 | 14 | 424 | 96.8 | 0 | 6 | 0 | 1,105 | 1,125 | 2,230 | 2,119 | 95.0 | 2,177 | 97.6 | 2,067 | 92.7 |
| Non-lowering of Standards (NLS) | 281 | 0 | 247 | 28 | 6 | 275 | 97.9 | 0 | 0 | 0 | 573 | 586 | 1,159 | 1,119 | 96.5 | 1,144 | 98.7 | 1,104 | 95.3 |
| all | 1,677 | 0 | 1,430 | 210 | 37 | 1,640 | 97.8 | 8 | 12 | 0 | 3,848 | 3,940 | 7,788 | 7,498 | 96.3 | 7,682 | 98.6 | 7,394 | 94.9 |

Note: Output columns are over parsed outputs: 'empty' = both lists empty, 'valid' = every quote passes, 'partial' = some pass, 'invalid' = none passes; 'grounded' = valid or partial. Quote columns are over non-empty grounding quotes on either side. Quotes are not paired across sides.
