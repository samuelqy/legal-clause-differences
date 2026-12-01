**Experiment 2: grounding lists (prompt v4), by clause type**

| clause type | parsed outputs | empty | valid | partial | invalid | grounded | grounded % | empty list A | empty list B | both empty | quotes A | quotes B | quotes | verbatim | verbatim % | non-degenerate | non-degenerate % | all checks | all checks % |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Expropriation | 907 | 0 | 692 | 160 | 55 | 852 | 93.9 | 1 | 3 | 0 | 1,868 | 1,886 | 3,754 | 3,638 | 96.9 | 3,576 | 95.3 | 3,463 | 92.2 |
| Transfers | 642 | 0 | 469 | 134 | 39 | 603 | 93.9 | 0 | 1 | 0 | 1,491 | 1,524 | 3,015 | 2,903 | 96.3 | 2,893 | 96.0 | 2,785 | 92.4 |
| National Treatment | 397 | 0 | 292 | 92 | 13 | 384 | 96.7 | 0 | 0 | 0 | 827 | 824 | 1,651 | 1,548 | 93.8 | 1,608 | 97.4 | 1,506 | 91.2 |
| Most-Favoured-Nation Treatment | 439 | 0 | 336 | 88 | 15 | 424 | 96.6 | 0 | 1 | 0 | 871 | 863 | 1,734 | 1,655 | 95.4 | 1,683 | 97.1 | 1,605 | 92.6 |
| General Exception Clause | 530 | 0 | 393 | 116 | 21 | 509 | 96.0 | 0 | 1 | 0 | 1,140 | 1,228 | 2,368 | 2,213 | 93.5 | 2,281 | 96.3 | 2,135 | 90.2 |
| all | 2,915 | 0 | 2,182 | 590 | 143 | 2,772 | 95.1 | 1 | 6 | 0 | 6,197 | 6,325 | 12,522 | 11,957 | 95.5 | 12,041 | 96.2 | 11,494 | 91.8 |

Note: Output columns are over parsed outputs: 'empty' = both lists empty, 'valid' = every quote passes, 'partial' = some pass, 'invalid' = none passes; 'grounded' = valid or partial. Quote columns are over non-empty grounding quotes on either side. Quotes are not paired across sides.
