**Experiment 2: grounding lists (prompt v4), by clause type**

| clause type | parsed outputs | empty | valid | partial | invalid | grounded | grounded % | empty list A | empty list B | both empty | quotes A | quotes B | quotes | verbatim | verbatim % | non-degenerate | non-degenerate % | all checks | all checks % |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Expropriation | 907 | 0 | 313 | 261 | 333 | 574 | 63.3 | 0 | 0 | 0 | 1,563 | 1,323 | 2,886 | 2,753 | 95.4 | 2,009 | 69.6 | 1,923 | 66.6 |
| Transfers | 640 | 0 | 212 | 198 | 230 | 410 | 64.1 | 0 | 0 | 0 | 1,311 | 1,212 | 2,523 | 2,402 | 95.2 | 1,901 | 75.3 | 1,821 | 72.2 |
| National Treatment | 399 | 0 | 151 | 123 | 125 | 274 | 68.7 | 0 | 0 | 0 | 629 | 556 | 1,185 | 1,072 | 90.5 | 870 | 73.4 | 783 | 66.1 |
| Most-Favoured-Nation Treatment | 441 | 0 | 175 | 110 | 156 | 285 | 64.6 | 0 | 1 | 0 | 659 | 604 | 1,263 | 1,196 | 94.7 | 873 | 69.1 | 818 | 64.8 |
| General Exception Clause | 529 | 0 | 144 | 182 | 203 | 326 | 61.6 | 0 | 1 | 0 | 1,031 | 993 | 2,024 | 1,821 | 90.0 | 1,498 | 74.0 | 1,355 | 66.9 |
| all | 2,916 | 0 | 995 | 874 | 1,047 | 1,869 | 64.1 | 0 | 2 | 0 | 5,193 | 4,688 | 9,881 | 9,244 | 93.6 | 7,151 | 72.4 | 6,700 | 67.8 |

Note: Output columns are over parsed outputs: 'empty' = both lists empty, 'valid' = every quote passes, 'partial' = some pass, 'invalid' = none passes; 'grounded' = valid or partial. Quote columns are over non-empty grounding quotes on either side. Quotes are not paired across sides.
