**Dataset statistics (dataset A, counts only)**

| clause type | treaties | articles | multi-article treaties | article pairs | sentences | identical | matched | near-identical | unmatched | unique matched pairs | generated outputs | keyword vocabulary |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Expropriation | 47 | 47 | 0 | 100 | 259 | 77 | 335 | 11 | 269 | 252 | 252 | 44 |
| Transfers | 45 | 45 | 0 | 100 | 363 | 67 | 580 | 5 | 388 | 377 | 377 | 30 |
| National Treatment | 31 | 48 | 17 | 100 | 141 | 33 | 223 | 3 | 78 | 146 | 146 | 23 |
| Most-Favoured-Nation Treatment | 35 | 51 | 16 | 100 | 161 | 33 | 258 | 8 | 58 | 190 | 190 | 25 |
| General Exception Clause | 41 | 46 | 5 | 100 | 412 | 51 | 500 | 26 | 731 | 451 | 451 | 0 |
| Non-lowering of Standards (NLS) | 88 | 107 | 19 | 100 | 460 | 16 | 296 | 2 | 231 | 282 | 282 | 0 |
| all | 121 | 310 | 57 | 600 | 1,686 | 277 | 2,192 | 55 | 1,755 | 1,656 | 1,698 |  |

Note: 34 articles carry two clause-type labels (National Treatment and MFN) and are counted under each type; the 'all' row counts every article once. The per-type treaty counts therefore do not add up to the 'all' row.
Note: 'near-identical' counts matched pairs above the identical cosine threshold whose texts are not the same string; they are included in 'matched' and were generated. 'identical' counts exact string matches.
Note: 42 unique sentence pairs occur under two clause types and were generated once per type, since the prompt names the type; 'unique matched pairs' counts each sentence pair once, 'generated outputs' counts each generation.
