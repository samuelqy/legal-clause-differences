# Algorithm: Legal Treaty Sentence Pair Extraction

This document explains the algorithm used to extract and classify sentence pairs from legal treaty documents, based on Xiang et al.'s methodology.

---

## Overview

**Goal**: Find similar sentence pairs between legal treaty documents that differ in interesting ways (stylistic vs relevant differences).

**Input**:
- Pre-computed document pairs grouped by Category 2 (e.g., "Transfers", "Expropriation")
  — see Step 0 for how the original notebook generated them
- XML files containing treaty articles with sentences
- Metadata mapping article titles → Category 2, keywords → Category 3

**Output**: Sentence pairs labeled as STYLYSTIC, RELEVANT, or IRRELEVANT

---

## Step 0: Document Pair Sampling (original notebook only)

How `doc_pairs.json` was originally generated (in `similar_sentences.ipynb`, not in the reproduction scripts, which take the pairs as input):

```
For each Category 2:
  docs = all documents containing that category
  For i in range(20000):                  # draw budget per category
    doc1 = random.choice(docs)
    doc2 = random.choice(docs)
    Skip if doc1 == doc2 or pair already visited (either order)
    Mark pair visited
    Run Steps 1-5 on the pair
    Keep the pair only if it yields >= 1 labeled sentence pair
  Early stop for small categories: if len(docs) < 20 and all
  unordered pairs exhausted, break
```

Key points:
- Pair selection is **pure random sampling** with a per-category budget of 20,000 draws — no similarity, country, or date criterion. All thresholds (0.7 article alignment, sentence score bands) are downstream of selection.
- **No random seed is set**, so the exact pair set is unreproducible from the notebook; `doc_pairs.json` was extracted from the original run's output for exact reproduction.

---

## Step 1: Extract Sentences from Documents

For each XML document:
1. Parse XML structure: `<treaty><main><body><div type="article">`
2. For each article:
   - Get `article.num` (e.g., "3") and `article.title` (e.g., "Protection of Investments")
   - Map title → Category 2 using metadata
   - Skip if Category 2 not in target categories
3. Extract sentences two ways:
   - `sentences_broken`: Split on periods (finer granularity)
   - `sentences_unbroken`: Keep longer chunks
4. Cache per document with article info (num, title, cat2, sentences)

**Known bug**: Line `if len(sent[0]) <= 3: sent = sent.split(' ', 1)[1]` checks first character length (always 1), so it drops the first word of every sentence (~3.7% affected).

---

## Step 2: Encode All Sentences

1. Collect all unique sentences from all documents
2. Batch encode with Legal-BERT: `model.encode(all_sentences, batch_size=128)`
3. Create `embedding_cache`: {sentence_text → embedding_vector}

---

## Step 3: Article Alignment

For each document pair (doc1, doc2, category2):

```
For doc1_article in doc1.articles where cat2 matches:
  For doc2_article in doc2.articles where cat2 matches:
    emb1 = mean(embeddings of sentences_broken in doc1_article)
    emb2 = mean(embeddings of sentences_unbroken in doc2_article)
    similarity = cosine_similarity(emb1, emb2)

    if similarity >= 0.7:
      alignment_match[doc1_article_idx] = doc2_article_idx
      break  # Greedy: one-to-one matching
```

---

## Step 4: Sentence Pairing

For each aligned article-pair:

### 4A. Compute Similarity Matrix
```
scores[i,j] = cosine_similarity(
  embedding_cache[article1_sentences[i]],
  embedding_cache[article2_sentences[j]]
)
```

### 4B. Exclude Identical Sentences
- Mark pairs with score > 0.999 as visited (not interesting)

### 4C. Filter to Range
- Keep only scores in [0.8, 1.0)

### 4D. Greedy Extraction
```
Sort pairs by score (highest first)
While pairs remain:
  Pop highest score pair
  If neither sentence visited:
    Add to results
    Mark both as visited
```

---

## Step 5: Classification

For each candidate pair, check conditions in order:

### STYLYSTIC (same meaning, different phrasing)
```
if s1_cat3 == s2_cat3           # Same keywords
   and 0.965 < score < 0.98     # Narrow range
   and both sentences >= 5 words
   and length diff <= 20 chars
→ Label: STYLYSTIC
```
Example: "fair and equitable treatment" vs "equitable and fair treatment"

### RELEVANT (different concepts, high similarity)
```
if s1_cat3 != s2_cat3           # Different keywords
   and iou(s1_cat3, s2_cat3) < 1/3  # Low overlap
   and score > 0.9
   and both sentences >= 5 words
   and length diff <= 20 chars
→ Label: RELEVANT
```
Example: Similar text but one mentions "national treatment", other mentions "MFN treatment"

### IRRELEVANT (moderately similar, unrelated)
```
if 0.84 < score < 0.85          # Extremely narrow range
   and both sentences >= 5 words
   and length diff <= 20 chars
→ Label: IRRELEVANT
```
Example: Generic legal language that appears similar but discusses different topics

### Otherwise
Candidate is discarded (not added to results)

---

## Score Ranges Visualization

```
0.0        0.8      0.84-0.85    0.9      0.965-0.98   0.999    1.0
|----------|-----------|---------|---------|-----------|--------|
   Filter     Filter    IRRELEVANT  RELEVANT  STYLYSTIC   Filter  Identical
  (too diff)   (gap)                (if diff   (if same   (gap)   (excluded)
                                    cat3)      cat3)
```

**Key insight**: Large gaps where candidates get filtered (0.85-0.965, 0.98-0.999)

---

## Algorithm Verification

Both `process_pairs.py` and `process_pairs_with_articles.py` implement identical algorithms:

| Component | Status |
|-----------|--------|
| Helper functions (elem2sent, iou, load_metadata, get_cat3) | Identical |
| Sentence extraction | Identical |
| Embedding encoding (batch_size=128) | Identical |
| Article alignment (threshold 0.7) | Identical |
| Sentence similarity computation | Identical |
| Classification logic & thresholds | Identical |

**Only differences**:
- Output format: flat Excel vs hierarchical JSON
- Path handling: new script handles path conversion

Verification: Both produce exactly 12,968 sentence pairs with identical labels and scores.

---

## Output Statistics

- 12,479 document pairs
- 12,508 article-pairs aligned (avg 1.00 per doc-pair)
- 12,968 sentence-pairs accepted (avg 1.04 per article-pair)

### Label Distribution
- STYLYSTIC: ~65% (same legal meaning, different wording)
- IRRELEVANT: ~19% (different topics)
- RELEVANT: ~16% (different legal meaning, similar text)

### Why So Sparse?
Most candidate pairs fail the strict filters. Example:
- Candidate 1: score=0.972 → ✅ STYLYSTIC
- Candidate 2: score=0.951 → ❌ FILTERED (in gap)
- Candidate 3: score=0.883 → ❌ FILTERED (in gap)
- Candidate 4: score=0.847 → ❌ FILTERED (not in 0.84-0.85)
- Candidate 5: score=0.999 → ❌ FILTERED (too identical)

---

## Design Decisions

1. **Greedy Matching**: Each sentence used at most once - prevents domination but may miss valid pairs
2. **Asymmetric Sentence Types**: Doc1 uses broken sentences, Doc2 uses unbroken - provides different granularities
3. **Narrow Score Ranges**: Ensures high-quality pairs, sacrifices recall for precision
4. **Category 3 Requirements**: Forces semantic grounding - STYLYSTIC/RELEVANT must have keywords, IRRELEVANT explicitly has none

---

## Reproduction

```bash
# Generate hierarchical JSON from pre-computed document pairs
python process_pairs_with_articles.py \
    --pairs doc_pairs.json \
    --output-json hierarchical_pairs.json

# Verify against original (should match 12,965 entries)
python compare_excel.py reproduced.xlsx original.xlsx
```

Note: Original notebook does not set random seed, so `doc_pairs.json` was extracted from the original run for exact reproduction.
