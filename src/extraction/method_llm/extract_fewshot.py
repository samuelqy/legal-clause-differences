"""
Few-shot LLM method for scope and bindingness extraction.
Uses N-shot in-context learning with examples loaded from fewshot file.
"""

from pathlib import Path
import os
import json

DEFAULT_MODEL = "meta-llama/Llama-3.3-70B-Instruct"
DEFAULT_NUM_SHOTS = 5

PROMPTS_DIR = Path(__file__).parent / "prompts"
# src/extraction/data/labeled/nls_fewshot_15.json (was one level too high: src/data/...)
FEWSHOT_FILE = Path(__file__).parent.parent / "data" / "labeled" / "nls_fewshot_15.json"

# Normalize variations
NORMALIZE = {
    "labor": "labour",
    "environment": "environmental",
}

_llm_cache = {}  # model_id -> (llm, tokenizer)
_fewshot_examples = None

def load_fewshot_examples():
    """Load few-shot examples from file."""
    global _fewshot_examples
    if _fewshot_examples is None:
        with open(FEWSHOT_FILE) as f:
            _fewshot_examples = json.load(f)
        print(f"Loaded {len(_fewshot_examples)} few-shot examples")
    return _fewshot_examples

def build_scope_prompt(num_shots: int = DEFAULT_NUM_SHOTS) -> str:
    """Build scope extraction prompt with N examples."""
    examples = load_fewshot_examples()[:num_shots]

    prompt = """Extract all policy domains that are protected in this treaty clause.

Common domains include: environmental, labour, health, safety

Here are some examples:
"""
    for ex in examples:
        prompt += f"""
---
ARTICLE:
{ex['article_text']}

DOMAINS: {ex['scope']}"""

    prompt += """
---

Now extract the domains from this article:

ARTICLE:
{article_text}

Respond with ONLY a comma-separated list of domains mentioned. Use lowercase.

DOMAINS:"""
    return prompt

def build_bindingness_prompt(num_shots: int = DEFAULT_NUM_SHOTS) -> str:
    """Build bindingness classification prompt with N examples."""
    examples = load_fewshot_examples()[:num_shots]

    prompt = """Classify the legal obligation strength of this treaty clause.

Categories:
- mandatory: Binding legal obligations using imperative modal verbs. Parties are legally prohibited from lowering standards.
  Key markers: "shall not", "shall", "may not", "must not", "will ensure", "no party may"
- hortatory: Expectations or best-effort obligations. Softer language creating political/moral commitments rather than strict legal duties.
  Key markers: "should not", "should", "shall endeavour", "strive to ensure"
- aspirational: Weakest form - merely acknowledges that lowering standards is inappropriate. No operative obligation, only recognition statements.
  Key markers: "recognise that it is inappropriate", "do not encourage", "recognize the unacceptability"

Here are some examples:
"""
    for ex in examples:
        prompt += f"""
---
ARTICLE:
{ex['article_text']}

CLASSIFICATION: {ex['bindingness']}"""

    prompt += """
---

Now classify this article:

ARTICLE:
{article_text}

Respond with ONLY one word: mandatory, hortatory, or aspirational

CLASSIFICATION:"""
    return prompt

def get_llm(model_id: str = None):
    model_id = model_id or DEFAULT_MODEL

    if model_id not in _llm_cache:
        os.environ["CUDA_VISIBLE_DEVICES"] = "0,1,2,3,4,5,6,7"
        from vllm import LLM
        from transformers import AutoTokenizer
        print(f"Loading LLM: {model_id} with TP=8")
        tokenizer = AutoTokenizer.from_pretrained(model_id)
        llm = LLM(
            model=model_id,
            max_model_len=8192,
            gpu_memory_utilization=0.8,
            tensor_parallel_size=8
        )
        _llm_cache[model_id] = (llm, tokenizer)

    return _llm_cache[model_id]

def parse_scope(response: str) -> list[str]:
    """Parse LLM response into list of scope domains."""
    response = response.strip().lower()
    if not response:
        return []

    domains = [d.strip() for d in response.split(',')]
    domains = [d for d in domains if d]

    normalized = []
    for d in domains:
        d = NORMALIZE.get(d, d)
        if d in ['environmental', 'labour', 'health', 'safety']:
            normalized.append(d)

    return sorted(set(normalized))

def parse_bindingness(response: str) -> str:
    """Parse LLM response into bindingness category."""
    response = response.strip().lower()
    first_word = response.split()[0] if response else ""

    if first_word in ['mandatory', 'binding']:
        return 'mandatory'
    elif first_word in ['hortatory', 'recommendation']:
        return 'hortatory'
    elif first_word in ['aspirational', 'recognition']:
        return 'aspirational'
    else:
        if 'mandatory' in response:
            return 'mandatory'
        elif 'hortatory' in response:
            return 'hortatory'
        else:
            return 'aspirational'

def extract_scope(text: str, article_idx: int = None, model_id: str = None, num_shots: int = DEFAULT_NUM_SHOTS) -> list[str]:
    """Extract scope using few-shot LLM."""
    from vllm import SamplingParams

    llm, tokenizer = get_llm(model_id)
    prompt_template = build_scope_prompt(num_shots)

    messages = [{"role": "user", "content": prompt_template.format(article_text=text)}]
    # Support disabling thinking mode for Qwen3 base models
    enable_thinking = os.environ.get("ENABLE_THINKING", "").lower() != "false"
    try:
        prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True, enable_thinking=enable_thinking)
    except TypeError:
        prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)

    params = SamplingParams(temperature=0, max_tokens=50, stop=["\n\n"])
    outputs = llm.generate([prompt], params)

    response = outputs[0].outputs[0].text.strip()
    return parse_scope(response)

def extract_bindingness(text: str, article_idx: int = None, model_id: str = None, num_shots: int = DEFAULT_NUM_SHOTS) -> str:
    """Classify bindingness using few-shot LLM."""
    from vllm import SamplingParams

    llm, tokenizer = get_llm(model_id)
    prompt_template = build_bindingness_prompt(num_shots)

    messages = [{"role": "user", "content": prompt_template.format(article_text=text)}]
    # Support disabling thinking mode for Qwen3 base models
    enable_thinking = os.environ.get("ENABLE_THINKING", "").lower() != "false"
    try:
        prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True, enable_thinking=enable_thinking)
    except TypeError:
        prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)

    params = SamplingParams(temperature=0, max_tokens=10, stop=["\n"])
    outputs = llm.generate([prompt], params)

    response = outputs[0].outputs[0].text.strip()
    return parse_bindingness(response)
