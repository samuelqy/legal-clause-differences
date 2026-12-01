# src/evidence: Chapter 6, evidence grounding

For each of the 132 NLS clauses and each assigned value (scope labels,
bindingness class), locate the verbatim span of the clause text that supports
the value. Three methods are compared. All outputs are written under
`mnt/evidence/`.

## Methods

| method | code | model | GPU |
|---|---|---|---|
| zero-shot LLM | `extract_evidence.py` | Qwen3-30B-A3B-Instruct-2507, Qwen3.6-35B-A3B, Qwen3.8-27B, served with vLLM | yes |
| keyword rules | `rule_evidence.py` | none | no |
| embedding retrieval | `embed_evidence.py` | Qwen3-Embedding 0.6B / 4B / 8B | yes |
| reranking of the embedding candidates | `rerank_evidence.py` | Qwen3-Reranker 0.6B / 8B | yes |

Prompts of the LLM method: `prompts/scope_evidence.txt`,
`prompts/bindingness_evidence.txt`.

`ch6_stats.py` reads the finished runs and computes every number quoted in the
chapter: the mechanical checks (verbatim quotation, unique localization,
non-degenerate span), label discrimination on scope, and the agreement of each
retrieval method with the reference LLM run.

## Configs and outputs

| config | run | output in `mnt/evidence/` |
|---|---|---|
| `0816_pilot.yaml` | LLM, first 10 clauses | `evidence_zeroshot_pilot.json` |
| `0816.yaml`, `0816_qwen36.yaml`, `0816_qwen38.yaml` | LLM, three models, first run | `evidence_zeroshot.json`, `evidence_zeroshot_qwen3_6_35b_a3b.json`, `evidence_zeroshot_qwen3_8_27b.json` |
| `0818.yaml`, `0818_qwen36.yaml`, `0818_qwen38.yaml` | LLM, three models, the runs the statistics use | `evidence_zeroshot_0818.json`, `evidence_zeroshot_qwen3_6_35b_a3b_0818.json`, `evidence_zeroshot_qwen3_8_27b_0818.json` |
| `0822_rule.yaml` | keyword rules | `evidence_rule.json` |
| `0816_embed.yaml` | embedding retrieval | `evidence_embed_qwen3_{0_6b,4b,8b}.json` and `*_vectors.npz` (vectors not shipped) |
| `0906_stats.yaml` | statistics | `ch6_stats_0906.json` |

## Run

From the repository root.

```
# no GPU
bash src/evidence/scripts/run_evidence_rule.sh
bash src/evidence/scripts/run_ch6_stats.sh

# GPU
bash src/evidence/scripts/run_evidence_zeroshot.sh src/evidence/configs/0818.yaml
python3 -m src.evidence.embed_evidence --config src/evidence/configs/0816_embed.yaml
python3 -m src.evidence.embed_evidence --model Qwen/Qwen3-Embedding-0.6B --tag qwen3_0_6b
python3 -m src.evidence.rerank_evidence --model Qwen/Qwen3-Reranker-0.6B --tag qwen3_rerank_0_6b
```

`run_evidence_zeroshot.sh` starts a vLLM server on the port named in the
config (or reuses one already listening there), runs the extraction and stops
the server.
