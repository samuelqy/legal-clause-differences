"""
Zero-shot LLM method for scope and bindingness extraction.
Uses vLLM for inference.

Prompts are loaded from text files in the prompts/ directory.
Set SCOPE_PROMPT and BINDINGNESS_PROMPT env vars to use custom prompt files.
"""

from pathlib import Path
import os

DEFAULT_MODEL = "meta-llama/Llama-3.3-70B-Instruct"

PROMPTS_DIR = Path(__file__).parent / "prompts"

def load_prompt(name: str) -> str:
    """Load prompt from file."""
    path = PROMPTS_DIR / f"{name}.txt"
    with open(path) as f:
        return f.read()

# Normalize variations
NORMALIZE = {
    "labor": "labour",
    "environment": "environmental",
}

_llm_cache = {}  # model_id -> (llm, tokenizer)
_prompts = {}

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
            gpu_memory_utilization=0.9,
            tensor_parallel_size=8
        )
        _llm_cache[model_id] = (llm, tokenizer)

    return _llm_cache[model_id]

def get_prompt(name: str) -> str:
    """Get prompt, loading from file if not cached."""
    if name not in _prompts:
        _prompts[name] = load_prompt(name)
        print(f"Loaded prompt: {name}")
    return _prompts[name]

def parse_scope(response: str, is_thinking_model: bool = False) -> list[str]:
    """Parse LLM response into list of scope domains."""
    # For thinking models: only parse content AFTER </think> tag
    if is_thinking_model and '</think>' in response:
        response = response.split('</think>')[-1]
    response = response.strip().lower()
    if not response:
        return []

    # Find all valid domain words anywhere in the response
    normalized = []
    for word in response.replace(',', ' ').split():
        word = word.strip('.,;:!?()[]')
        word = NORMALIZE.get(word, word)
        if word in ['environmental', 'labour', 'health', 'safety']:
            normalized.append(word)

    return sorted(set(normalized))

def parse_bindingness(response: str, is_thinking_model: bool = False) -> str:
    """Parse LLM response into bindingness category."""
    # For thinking models: only parse content AFTER </think> tag
    if is_thinking_model and '</think>' in response:
        response = response.split('</think>')[-1]
    response = response.strip().lower()

    # Try to find classification at the end (after CoT reasoning)
    # Look for the last occurrence of a category word
    words = response.split()
    last_category = None
    for word in reversed(words):
        word = word.strip('.,;:!?')
        if word in ['mandatory', 'binding']:
            last_category = 'mandatory'
            break
        elif word in ['hortatory', 'recommendation']:
            last_category = 'hortatory'
            break
        elif word in ['aspirational', 'recognition']:
            last_category = 'aspirational'
            break

    if last_category:
        return last_category

    # Fallback: check first word
    first_word = words[0] if words else ""
    if first_word in ['mandatory', 'binding']:
        return 'mandatory'
    elif first_word in ['hortatory', 'recommendation']:
        return 'hortatory'
    elif first_word in ['aspirational', 'recognition']:
        return 'aspirational'

    # Failed to parse - return None
    return None

def extract_scope(text: str, article_idx: int = None, model_id: str = None) -> list[str]:
    """Extract scope using LLM."""
    from vllm import SamplingParams

    llm, tokenizer = get_llm(model_id)
    prompt_template = get_prompt("scope")

    messages = [{"role": "user", "content": prompt_template.format(article_text=text)}]
    # Support disabling thinking mode for Qwen3 base models
    enable_thinking = os.environ.get("ENABLE_THINKING", "").lower() != "false"
    try:
        prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True, enable_thinking=enable_thinking)
    except TypeError:
        # Fallback for models that don't support enable_thinking
        prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)

    # Increase max_tokens for thinking models
    is_thinking = "think" in (model_id or "").lower()
    max_tokens = 1024 if is_thinking else 50
    stop_tokens = None if is_thinking else ["\n\n"]

    params = SamplingParams(temperature=0, max_tokens=max_tokens, stop=stop_tokens)
    outputs = llm.generate([prompt], params)

    response = outputs[0].outputs[0].text.strip()
    return parse_scope(response, is_thinking_model=is_thinking)

def extract_bindingness(text: str, article_idx: int = None, model_id: str = None) -> str:
    """Classify bindingness using LLM."""
    from vllm import SamplingParams

    llm, tokenizer = get_llm(model_id)
    # Allow selecting prompt version via env var (default: bindingness_v2)
    prompt_name = os.environ.get("BINDINGNESS_PROMPT", "bindingness_v2")
    prompt_template = get_prompt(prompt_name)

    messages = [{"role": "user", "content": prompt_template.format(article_text=text)}]
    # Support disabling thinking mode for Qwen3 base models
    enable_thinking = os.environ.get("ENABLE_THINKING", "").lower() != "false"
    try:
        prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True, enable_thinking=enable_thinking)
    except TypeError:
        # Fallback for models that don't support enable_thinking
        prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)

    # Increase max_tokens for CoT prompts (v3) or thinking models
    is_thinking = "think" in (model_id or "").lower()
    is_cot = "v3" in prompt_name or is_thinking
    max_tokens = 1024 if is_thinking else (512 if is_cot else 10)
    stop_tokens = None if is_cot else ["\n"]

    params = SamplingParams(temperature=0, max_tokens=max_tokens, stop=stop_tokens)
    outputs = llm.generate([prompt], params)

    response = outputs[0].outputs[0].text.strip()
    return parse_bindingness(response, is_thinking_model=is_thinking)
