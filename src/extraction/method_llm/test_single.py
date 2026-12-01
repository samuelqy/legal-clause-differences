"""
Test LLM on a single article to debug output.
"""

import os
os.environ["CUDA_VISIBLE_DEVICES"] = "4,5,6,7"

from vllm import LLM, SamplingParams
from transformers import AutoTokenizer

# MODEL = "Qwen/Qwen3-30B-A3B-Instruct-2507"
MODEL = "meta-llama/Llama-3.1-8B-Instruct"

# Article [17] BLEU - Togo BIT (2009) - LLM wrongly extracts health, safety
TEST_ARTICLE = """1. Recognising that each Contracting Party has the right to set its own standards of labour protection and to adopt or amend its appropriate laws accordingly, each Contracting Party shall ensure that its laws and regulations lay down labour standards consistent with the universally recognised rights of workers set forth in paragraph 6 of Article 1, and shall continuously improve such standards.
2. The Contracting Parties recognise that it is inappropriate to ease labour legislation in order to encourage investment. In this regard, each Contracting Party will ensure that it is not granted exemption or derogation from any other way to such legislation, nor be offered opportunities for exemption or derogation to promote the establishment, maintenance or expansion of an investment in its territory.
3. The Contracting Parties reaffirm their obligations as members of the International Labor Organization as well as that their commitments under the ILO Declaration on Fundamental Principles and Rights at Work and its follow-up. The Contracting Parties shall ensure that the universally accepted principles and rights of workers set forth in paragraph 6 of Article 1 are recognized and protected in their domestic legislation.
4. The Parties recognise that enhanced mutual cooperation provides opportunities to improve labour standards of protection. At the request of one of the Parties, the other Party shall accept that representatives of their Governments shall meet for consultations on any matter falling within the scope of this Article."""

SCOPE_PROMPT = """Extract all policy domains that are protected in this treaty clause.

Common domains include: environmental, labour, health, safety

ARTICLE:
{article_text}

Respond with ONLY a comma-separated list of domains mentioned. Use lowercase.
Example: environmental, health, safety

DOMAINS:"""

BINDINGNESS_PROMPT = """Classify the legal obligation strength of this treaty clause.

Categories:
- mandatory: Binding legal obligation (uses "shall not", "may not", "must not")
- hortatory: Soft law recommendation (uses "should not")
- aspirational: Recognition-only or best-efforts (uses "recognise that it is inappropriate", "strive to ensure")

ARTICLE:
{article_text}

Respond with ONLY one word: mandatory, hortatory, or aspirational

CLASSIFICATION:"""

if __name__ == "__main__":
    print(f"Loading model: {MODEL}")
    tokenizer = AutoTokenizer.from_pretrained(MODEL)
    llm = LLM(
        model=MODEL,
        max_model_len=4096,
        gpu_memory_utilization=0.8,
        tensor_parallel_size=4
    )

    # Test scope
    print("\n" + "="*70)
    print("SCOPE TEST")
    print("="*70)
    scope_content = SCOPE_PROMPT.format(article_text=TEST_ARTICLE)
    messages = [{"role": "user", "content": scope_content}]
    prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)

    print("\n--- PROMPT ---")
    print(scope_content)

    params = SamplingParams(temperature=0, max_tokens=50, stop=["\n\n"])
    outputs = llm.generate([prompt], params)
    response = outputs[0].outputs[0].text.strip()

    print("\n--- RAW RESPONSE ---")
    print(repr(response))
    print("\n--- EXPECTED ---")
    print("labour (only labour is mentioned in text)")

    # Test bindingness
    print("\n" + "="*70)
    print("BINDINGNESS TEST")
    print("="*70)
    bind_content = BINDINGNESS_PROMPT.format(article_text=TEST_ARTICLE)
    messages = [{"role": "user", "content": bind_content}]
    prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)

    print("\n--- PROMPT ---")
    print(bind_content)

    params = SamplingParams(temperature=0, max_tokens=10, stop=["\n"])
    outputs = llm.generate([prompt], params)
    response = outputs[0].outputs[0].text.strip()

    print("\n--- RAW RESPONSE ---")
    print(repr(response))
    print("\n--- EXPECTED ---")
    print("aspirational (uses 'recognise that it is inappropriate')")
