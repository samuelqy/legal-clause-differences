# Table 4: Model Size Comparison (Zero-shot, Llama Family)

Test set: n=117

## v2 Prompt (Refined Definitions)

| Model | Params | Scope F1 | Scope Exact | Bind Acc | Bind F1 |
|-------|--------|----------|-------------|----------|---------|
| Llama-3.2-1B | 1B | 64.43% | 5.98% | 25.64% | 13.61% |
| Llama-3.2-3B | 3B | 82.69% | 26.50% | 31.62% | 31.52% |
| Llama-3.1-8B | 8B | **96.93%** | **92.31%** | **81.20%** | **76.91%** |
| Llama-3.3-70B | 70B | 96.51% | 90.60% | 78.63% | 72.57% |

## v1 Prompt (Basic)

| Model | Params | Scope F1 | Scope Exact | Bind Acc | Bind F1 |
|-------|--------|----------|-------------|----------|---------|
| Llama-3.2-1B | 1B | 64.43% | 5.98% | 25.64% | 13.61% |
| Llama-3.2-3B | 3B | 82.69% | 26.50% | 28.21% | 28.18% |
| Llama-3.1-8B | 8B | **96.93%** | **92.31%** | **64.96%** | **57.79%** |

## v1 vs v2 Comparison (Bindingness Only)

| Model | v1 Acc | v2 Acc | Δ |
|-------|--------|--------|---|
| Llama-3.2-1B | 25.64% | 25.64% | +0% |
| Llama-3.2-3B | 28.21% | 31.62% | +3.4% |
| Llama-3.1-8B | 64.96% | 81.20% | **+16.2%** |

## Key Findings

1. **Clear scaling pattern**: 1B → 3B → 8B shows consistent improvement
2. **8B outperforms 70B** on bindingness (81.20% vs 78.63%)
3. **v2 prompt critical for larger models**: +16% gain on 8B, minimal effect on small models
4. **Small models (1B, 3B) insufficient** for legal text classification
5. **Scope extraction easier** than bindingness classification across all model sizes
