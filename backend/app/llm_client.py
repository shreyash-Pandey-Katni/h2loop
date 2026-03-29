import litellm, os, re, logging

logger = logging.getLogger("app.llm_client")

# Defaults from env — used when no per-request override is provided
DEFAULT_MODEL = os.getenv("LLM_MODEL", "ollama/qwen2.5-coder:7b")
DEFAULT_API_BASE = os.getenv("LLM_API_BASE", "http://localhost:11434")

# Provider configs: model prefix -> litellm model string + required env/api_base
PROVIDERS = {
    "ollama": {
        "format": "ollama/{model}",
        "api_base_env": "LLM_API_BASE",
        "api_base_default": "http://localhost:11434",
    },
    "github": {
        "format": "openai/{model}",
        "api_base": "https://models.inference.ai.azure.com",
        "api_key_env": "GITHUB_TOKEN",
    },
}

_SYSTEM_PROMPT = (
    "You are a Mermaid flowchart generator. "
    "Given a C function, output ONLY valid Mermaid flowchart syntax. "
    "No explanation. No markdown fences. No thinking. /no_think"
)

# -------------------------------------------------------------------------
# Few-shot prompt built via concatenation (avoids .format() mangling braces)
# -------------------------------------------------------------------------

_GENERATE_PROMPT_PREFIX = """\
Convert the C function to a Mermaid flowchart. Follow these examples EXACTLY.

CRITICAL RULES:
1. Define every node with a shape BEFORE using it in an edge.
2. (["..."]) = start/end/return. {"..."} = condition. ["..."] = statement.
3. for/while loops MUST use {"..."} diamond for the condition with -->|Yes| and -->|No| edges.
4. for/while loops MUST have a back-edge from the last body node back to the condition node.
5. return nodes MUST use (["..."]) stadium shape.
6. Inside node labels, use SINGLE QUOTES only. NEVER use double quotes inside brackets.
   Good: N1["printf('hello')"]
   Bad:  N1["printf(\"hello\")"]

Example 1 - for loop (NOTE: N3 is a diamond, N4 loops back to N3):
Input:
int sum(int* a, int n) {
    int s = 0;
    for (int i = 0; i < n; i++) {
        s += a[i];
    }
    return s;
}
Output:
flowchart TD
    N1(["sum"])
    N2["int s = 0"]
    N1 --> N2
    N3{"i < n"}
    N2 --> N3
    N4["s += a[i]"]
    N3 -->|Yes| N4
    N4 --> N3
    N5(["return s"])
    N3 -->|No| N5

Example 2 - while loop (NOTE: N2 is a diamond, N3 loops back to N2):
Input:
void countdown(int n) {
    while (n > 0) {
        printf("%d", n);
        n--;
    }
}
Output:
flowchart TD
    N1(["countdown"])
    N2{"n > 0"}
    N1 --> N2
    N3["printf('%d', n)"]
    N2 -->|Yes| N3
    N4["n--"]
    N3 --> N4
    N4 --> N2
    N5(["End"])
    N2 -->|No| N5

Example 3 - if/else:
Input:
void check(int x) {
    if (x > 0) {
        printf("pos");
    } else {
        printf("neg");
    }
    printf("done");
}
Output:
flowchart TD
    N1(["check"])
    N2{"x > 0"}
    N1 --> N2
    N3["printf('pos')"]
    N2 -->|Yes| N3
    N4["printf('neg')"]
    N2 -->|No| N4
    N5["printf('done')"]
    N3 --> N5
    N4 --> N5
    N6(["End"])
    N5 --> N6

Now convert this C function:
"""

_FIX_PROMPT_TEMPLATE = (
    'The Mermaid flowchart below has a syntax error:\n'
    '> {error}\n'
    '\n'
    'Fix it. Output ONLY the corrected Mermaid syntax.\n'
    '\n'
    'Rules:\n'
    '1. First line must be "flowchart TD".\n'
    '2. Define every node before using it in an edge.\n'
    '3. Use (["..."]) for start/end, {{"..."}} for conditions, ["..."] for statements.\n'
    '4. Brackets and quotes must be balanced on every line.\n'
    '5. At least one edge (-->) must exist.\n'
    '\n'
    'Example of valid syntax:\n'
    'flowchart TD\n'
    '    N1(["start"])\n'
    '    N2{{"x > 0"}}\n'
    '    N1 --> N2\n'
    '    N3(["return x"])\n'
    '    N2 -->|Yes| N3\n'
    '\n'
    'Invalid Mermaid:\n'
    '{mermaid}\n'
    '\n'
    'Original C function:\n'
    '{func_code}\n'
)


def _resolve_model(model: str | None) -> dict:
    """Resolve a model string like 'github/gpt-4o-mini' or 'ollama/granite4'
    into litellm completion kwargs (model, api_base, api_key)."""
    model_str = model or DEFAULT_MODEL

    # Split provider/model_name
    if "/" in model_str:
        provider, model_name = model_str.split("/", 1)
    else:
        # No prefix — pass through directly (e.g. "gpt-4o" for OpenAI)
        return {"model": model_str}

    config = PROVIDERS.get(provider)
    if not config:
        # Unknown provider — pass through as-is to litellm
        return {"model": model_str}

    kwargs: dict = {"model": config["format"].format(model=model_name)}

    # API base
    if "api_base" in config:
        kwargs["api_base"] = config["api_base"]
    elif "api_base_env" in config:
        kwargs["api_base"] = os.getenv(config["api_base_env"], config.get("api_base_default", ""))

    # API key
    if "api_key_env" in config:
        api_key = os.getenv(config["api_key_env"], "")
        if api_key:
            kwargs["api_key"] = api_key

    return kwargs


def _call(system: str, user: str, model: str | None = None) -> str:
    kwargs = _resolve_model(model)
    logger.debug("LLM call: model=%s", kwargs.get("model"))
    response = litellm.completion(
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        timeout=300,
        temperature=0,
        **kwargs,
    )
    content = response.choices[0].message.content
    if not content:
        return ""
    return content


def _clean_response(text: str) -> str:
    """Strip thinking tags, markdown fences, and extract the flowchart block."""
    if not text or not text.strip():
        return ""

    # 1. Strip <think>...</think> blocks
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)

    # 2. Strip markdown fences
    text = re.sub(r"^```(?:mermaid)?\s*\n?", "", text.strip(), flags=re.MULTILINE)
    text = re.sub(r"\n?```\s*$", "", text.strip(), flags=re.MULTILINE)

    # 3. Extract the flowchart block — find the header, then keep only lines
    #    that look like mermaid content (indented content, node defs, edges).
    match = re.search(r"(flowchart\s+(?:TD|LR|BT|RL|TB)\b)", text)
    if not match:
        return text.strip()

    lines = text[match.start():].splitlines()
    kept = [lines[0]]  # the header line
    for line in lines[1:]:
        stripped = line.strip()
        if not stripped or re.match(r"^\s+\S", line) or re.search(r"-->|---|\w+[\[\(\{]", stripped):
            kept.append(line)
        else:
            break
    return "\n".join(kept).strip()


def _build_prompt(func_code: str, signals_text: str | None = None) -> str:
    """Build the user prompt, optionally injecting pre-computed code signals."""
    parts = [_GENERATE_PROMPT_PREFIX]
    if signals_text:
        parts.append(signals_text + "\n\n")
    parts.append(func_code)
    return "".join(parts)


def generate(func_code: str, model: str | None = None, signals_text: str | None = None) -> str:
    prompt = _build_prompt(func_code, signals_text)
    return _clean_response(_call(_SYSTEM_PROMPT, prompt, model=model))


def generate_stream(func_code: str, model: str | None = None, signals_text: str | None = None):
    """Yield (token, accumulated) tuples for streaming LLM output."""
    kwargs = _resolve_model(model)
    prompt = _build_prompt(func_code, signals_text)
    logger.debug("LLM stream: model=%s", kwargs.get("model"))
    response = litellm.completion(
        messages=[
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
        stream=True,
        timeout=300,
        temperature=0,
        **kwargs,
    )
    accumulated = ""
    for chunk in response:
        delta = chunk.choices[0].delta.content
        if delta:
            accumulated += delta
            yield delta, accumulated
    return accumulated


def fix(mermaid: str, func_code: str, error: str = "Unknown syntax error", model: str | None = None) -> str:
    prompt = _FIX_PROMPT_TEMPLATE.format(mermaid=mermaid, func_code=func_code, error=error)
    return _clean_response(_call(_SYSTEM_PROMPT, prompt, model=model))
