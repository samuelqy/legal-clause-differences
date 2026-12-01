**Experiment 2: grounding lists (prompt v4), by clause type**

| clause type | parsed outputs | empty | valid | partial | invalid | grounded | grounded % | empty list A | empty list B | both empty | quotes A | quotes B | quotes | verbatim | verbatim % | non-degenerate | non-degenerate % | all checks | all checks % |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Expropriation | 252 | 0 | 237 | 15 | 0 | 252 | 100.0 | 0 | 1 | 0 | 589 | 570 | 1,159 | 1,143 | 98.6 | 1,158 | 99.9 | 1,142 | 98.5 |
| Transfers | 377 | 0 | 360 | 16 | 1 | 376 | 99.7 | 2 | 3 | 0 | 965 | 964 | 1,929 | 1,918 | 99.4 | 1,921 | 99.6 | 1,910 | 99.0 |
| National Treatment | 146 | 0 | 141 | 5 | 0 | 146 | 100.0 | 0 | 1 | 0 | 282 | 282 | 564 | 559 | 99.1 | 564 | 100.0 | 559 | 99.1 |
| Most-Favoured-Nation Treatment | 190 | 0 | 180 | 10 | 0 | 190 | 100.0 | 0 | 0 | 0 | 394 | 382 | 776 | 767 | 98.8 | 775 | 99.9 | 766 | 98.7 |
| General Exception Clause | 451 | 0 | 430 | 21 | 0 | 451 | 100.0 | 1 | 4 | 0 | 1,022 | 1,026 | 2,048 | 2,037 | 99.5 | 2,038 | 99.5 | 2,027 | 99.0 |
| Non-lowering of Standards (NLS) | 282 | 0 | 272 | 9 | 1 | 281 | 99.6 | 0 | 0 | 0 | 660 | 657 | 1,317 | 1,310 | 99.5 | 1,313 | 99.7 | 1,306 | 99.2 |
| all | 1,698 | 0 | 1,620 | 76 | 2 | 1,696 | 99.9 | 3 | 9 | 0 | 3,912 | 3,881 | 7,793 | 7,734 | 99.2 | 7,769 | 99.7 | 7,710 | 98.9 |

Note: Output columns are over parsed outputs: 'empty' = both lists empty, 'valid' = every quote passes, 'partial' = some pass, 'invalid' = none passes; 'grounded' = valid or partial. Quote columns are over non-empty grounding quotes on either side. Quotes are not paired across sides.
