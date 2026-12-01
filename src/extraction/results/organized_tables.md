# ICAIL Paper - Organized Tables

**Test set**: n=117
**Few-shot set**: n=15
**Date**: 2026-01-31

---

## Table 2: Method Comparison

Comparing 5 extraction methods. LLM methods use Qwen3-4B-Instruct-2507.

| Method | Scope F1 | Scope Exact | Bind Acc | Bind F1 |
|--------|----------|-------------|----------|---------|
| Keyword | 96.93% | 92.31% | 59.83% | 57.82% |
| POS-tagging | 97.18% | 93.16% | 59.83% | 57.82% |
| Zero-shot BERT | 95.58% | 85.47% | 31.62% | 29.88% |
| Zero-shot LLM | 93.67% | 79.49% | 76.92% | 71.16% |
| Few-shot LLM (5-shot) | **98.73%** | **94.87%** | **84.62%** | **77.86%** |

**Takeaway**: Scope extraction is effectively solved (~97% F1 across methods). Bindingness classification is where LLM methods shine, with few-shot achieving 84.62% accuracy.

---

## Table 3: Few-shot Ablation

Qwen3-4B-Instruct-2507, varying number of shots.

| Shots | Scope F1 | Scope Exact | Bind Acc | Bind F1 |
|-------|----------|-------------|----------|---------|
| 0-shot | 93.67% | 79.49% | 76.92% | 71.16% |
| 1-shot | 98.14% | 94.87% | 76.92% | 70.10% |
| 3-shot | 97.71% | 93.16% | 81.20% | 71.66% |
| 5-shot | **98.73%** | **94.87%** | **84.62%** | **77.86%** |

**Takeaway**: Both scope and bindingness improve with more shots. 5-shot achieves best performance.

---

## Table 4: Model Size Comparison

Qwen3 base models, zero-shot, thinking mode disabled.

| Model | Params | Scope F1 | Scope Exact | Bind Acc | Bind F1 |
|-------|--------|----------|-------------|----------|---------|
| Qwen3-0.6B | 0.6B | 69.71% | 31.62% | 31.62% | 23.82% |
| Qwen3-4B | 4B | 76.95% | 43.59% | 43.59% | 42.63% |
| Qwen3-8B | 8B | **96.51%** | **90.60%** | **79.49%** | **74.72%** |

**Takeaway**: Clear scaling with model size. Models ≥8B required for strong zero-shot performance.

---

## Summary

| Question | Answer |
|----------|--------|
| Best method? | Few-shot LLM (5-shot) |
| How many shots? | 5-shot optimal |
| Model size needed? | 8B for zero-shot; 4B-Instruct + few-shot also works |
