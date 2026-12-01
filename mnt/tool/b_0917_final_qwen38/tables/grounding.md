**Experiment 2: grounding lists (prompt v4), by clause type**

| clause type | parsed outputs | empty | valid | partial | invalid | grounded | grounded % | empty list A | empty list B | both empty | quotes A | quotes B | quotes | verbatim | verbatim % | non-degenerate | non-degenerate % | all checks | all checks % |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Expropriation | 905 | 1 | 855 | 47 | 2 | 902 | 99.7 | 1 | 1 | 1 | 1,899 | 1,900 | 3,799 | 3,751 | 98.7 | 3,792 | 99.8 | 3,744 | 98.6 |
| Transfers | 641 | 1 | 579 | 60 | 1 | 639 | 99.7 | 1 | 4 | 1 | 1,413 | 1,358 | 2,771 | 2,712 | 97.9 | 2,762 | 99.7 | 2,703 | 97.5 |
| National Treatment | 399 | 0 | 375 | 24 | 0 | 399 | 100.0 | 0 | 0 | 0 | 820 | 847 | 1,667 | 1,643 | 98.6 | 1,663 | 99.8 | 1,640 | 98.4 |
| Most-Favoured-Nation Treatment | 441 | 0 | 417 | 23 | 1 | 440 | 99.8 | 1 | 0 | 0 | 863 | 877 | 1,740 | 1,727 | 99.3 | 1,727 | 99.3 | 1,714 | 98.5 |
| General Exception Clause | 531 | 0 | 485 | 46 | 0 | 531 | 100.0 | 0 | 0 | 0 | 1,138 | 1,177 | 2,315 | 2,256 | 97.5 | 2,305 | 99.6 | 2,246 | 97.0 |
| all | 2,917 | 2 | 2,711 | 200 | 4 | 2,911 | 99.8 | 3 | 5 | 2 | 6,133 | 6,159 | 12,292 | 12,089 | 98.3 | 12,249 | 99.7 | 12,047 | 98.0 |

Note: Output columns are over parsed outputs: 'empty' = both lists empty, 'valid' = every quote passes, 'partial' = some pass, 'invalid' = none passes; 'grounded' = valid or partial. Quote columns are over non-empty grounding quotes on either side. Quotes are not paired across sides.
