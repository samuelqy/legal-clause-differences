**Contrast groups by same_meaning and kind, with consistency flags**

| clause type | parsed outputs | same_meaning true | same_meaning false | contrast groups | stylistic in true | meaning in true | stylistic in false | meaning in false | kind missing | explanation empty | grounding malformed | false without contrast | false without meaning kind | true with meaning kind | contrast not in explanation | any flag | stylistic not in explanation |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Expropriation | 907 | 3 | 904 | 2,149 | 10 | 0 | 273 | 1,860 | 6 | 0 | 0 | 0 | 1 | 0 | 26 | 27 | 131 |
| Transfers | 642 | 6 | 636 | 1,762 | 22 | 0 | 149 | 1,583 | 8 | 0 | 0 | 0 | 1 | 0 | 46 | 39 | 68 |
| National Treatment | 397 | 6 | 391 | 1,017 | 22 | 1 | 133 | 857 | 4 | 0 | 0 | 0 | 0 | 1 | 9 | 13 | 65 |
| Most-Favoured-Nation Treatment | 439 | 3 | 436 | 1,037 | 13 | 0 | 124 | 900 | 0 | 0 | 0 | 0 | 0 | 0 | 6 | 6 | 56 |
| General Exception Clause | 530 | 36 | 494 | 1,316 | 128 | 1 | 95 | 1,075 | 17 | 0 | 0 | 0 | 1 | 1 | 37 | 35 | 73 |
| all | 2,915 | 54 | 2,861 | 7,281 | 195 | 2 | 774 | 6,275 | 35 | 0 | 0 | 0 | 3 | 2 | 124 | 120 | 393 |

Note: Flags are mechanical checks of the prompt's own rules, not correctness. 'contrast not in explanation' is a lexical heuristic over meaning groups: a meaning group none of whose content words occurs in the explanation. 'stylistic not in explanation' is the same count over stylistic groups, reported but not a flag (stylistic groups may be covered collectively).
