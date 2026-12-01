**Contrast groups by same_meaning and kind, with consistency flags**

| clause type | parsed outputs | same_meaning true | same_meaning false | contrast groups | stylistic in true | meaning in true | stylistic in false | meaning in false | kind missing | explanation empty | grounding malformed | false without contrast | false without meaning kind | true with meaning kind | contrast not in explanation | any flag | stylistic not in explanation |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Expropriation | 907 | 1 | 906 | 1,917 | 2 | 0 | 63 | 1,852 | 0 | 0 | 0 | 0 | 0 | 0 | 21 | 19 | 2 |
| Transfers | 640 | 2 | 638 | 1,616 | 6 | 0 | 89 | 1,521 | 0 | 0 | 0 | 0 | 0 | 0 | 25 | 18 | 13 |
| National Treatment | 399 | 2 | 397 | 765 | 5 | 0 | 27 | 733 | 0 | 0 | 0 | 0 | 0 | 0 | 4 | 4 | 4 |
| Most-Favoured-Nation Treatment | 441 | 2 | 439 | 831 | 6 | 0 | 26 | 797 | 2 | 0 | 0 | 0 | 1 | 0 | 3 | 4 | 1 |
| General Exception Clause | 529 | 39 | 490 | 1,259 | 95 | 0 | 33 | 1,121 | 10 | 0 | 0 | 0 | 4 | 0 | 56 | 30 | 13 |
| all | 2,916 | 46 | 2,870 | 6,388 | 114 | 0 | 238 | 6,024 | 12 | 0 | 0 | 0 | 5 | 0 | 109 | 75 | 33 |

Note: Flags are mechanical checks of the prompt's own rules, not correctness. 'contrast not in explanation' is a lexical heuristic over meaning groups: a meaning group none of whose content words occurs in the explanation. 'stylistic not in explanation' is the same count over stylistic groups, reported but not a flag (stylistic groups may be covered collectively).
