"""Shared LLM wrapper for the multi-step coaching pipeline.

Provides `call_llm()` for free-text responses and `call_llm_json()` for
structured JSON outputs.  Both call Ollama via litellm so we get
automatic retries, timeout handling, and consistent logging.

Langfuse integration: litellm callbacks automatically trace every LLM
call (prompt, response, tokens, latency) to Langfuse.  Handlers pass
``metadata`` dicts to group calls under a single trace per user message.

Designed for small models (qwen2.5:1.5b+) running on CPU.
"""

import json
import logging
import os
import re

import litellm

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Config (read once at import, overridable via env vars)
# ---------------------------------------------------------------------------

OLLAMA_HOST = os.getenv("OLLAMA_HOST", "localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:1.5b")

# ---------------------------------------------------------------------------
# Langfuse via litellm callbacks — automatic tracing of every LLM call
# ---------------------------------------------------------------------------

LANGFUSE_PUBLIC_KEY = os.getenv("LANGFUSE_PUBLIC_KEY", "")
if LANGFUSE_PUBLIC_KEY:
    litellm.success_callback = ["langfuse"]
    litellm.failure_callback = ["langfuse"]
    logger.info("Langfuse callbacks enabled via litellm")
else:
    logger.info("Langfuse callbacks disabled (no LANGFUSE_PUBLIC_KEY)")

# Silence litellm's verbose logging
litellm.set_verbose = False

# Default system prompts
_SYSTEM_JSON = (
    "Tu es un assistant JSON. Tu réponds uniquement avec du JSON valide. "
    "Pas de texte avant, pas de texte après, juste le JSON."
)

_SYSTEM_COACH = (
    "Tu es UsAIn Bot, un coach de course à pied expert et bienveillant. "
    "Tu réponds toujours en français, de façon concise et motivante."
)


# ---------------------------------------------------------------------------
# JSON extraction helper
# ---------------------------------------------------------------------------


def extract_json(text: str) -> dict | None:
    """Extract a JSON object from text that may contain markdown fences.

    Tries three strategies in order:
    1. Direct ``json.loads()``
    2. Extract from ```json ... ``` fenced blocks
    3. Find the first ``{ ... }`` substring
    """
    # Strategy 1: direct parse
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Strategy 2: fenced code block
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass

    # Strategy 3: first { ... } block
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        try:
            return json.loads(text[start : end + 1])
        except json.JSONDecodeError:
            pass

    logger.warning("Failed to extract JSON from LLM response: %s", text[:300])
    return None


# ---------------------------------------------------------------------------
# Core LLM call
# ---------------------------------------------------------------------------


def call_llm(
    messages: list[dict],
    *,
    system: str | None = None,
    temperature: float = 0.7,
    num_ctx: int = 4096,
    metadata: dict | None = None,
) -> str:
    """Call the Ollama LLM and return the raw text response.

    Parameters
    ----------
    messages : list[dict]
        Conversation messages (``{"role": "...", "content": "..."}``).
        A system message is prepended if *system* is provided.
    system : str, optional
        System prompt.  Prepended to *messages* as role ``"system"``.
    temperature : float
        Sampling temperature (0.1 = deterministic, 0.7 = creative).
    num_ctx : int
        Context window size in tokens.
    metadata : dict, optional
        Langfuse trace metadata.  Forwarded to litellm for automatic
        tracing.  Typical keys: ``trace_id``, ``trace_name``,
        ``generation_name``, ``trace_user_id``, ``tags``.

    Returns
    -------
    str
        The raw text content of the model's response.
    """
    full_messages = list(messages)  # shallow copy
    if system:
        full_messages.insert(0, {"role": "system", "content": system})

    model_id = f"ollama_chat/{OLLAMA_MODEL}"
    api_base = f"http://{OLLAMA_HOST}"

    logger.debug(
        "LLM call: model=%s, temperature=%.1f, num_ctx=%d, msgs=%d",
        OLLAMA_MODEL,
        temperature,
        num_ctx,
        len(full_messages),
    )

    response = litellm.completion(
        model=model_id,
        messages=full_messages,
        api_base=api_base,
        api_key="ollama",
        temperature=temperature,
        num_ctx=num_ctx,
        metadata=metadata or {},
    )

    content = response.choices[0].message.content.strip()
    logger.info("LLM response (%d chars): %s", len(content), content[:200])
    return content


def call_llm_json(
    messages: list[dict],
    *,
    system: str | None = None,
    temperature: float = 0.2,
    num_ctx: int = 4096,
    metadata: dict | None = None,
) -> dict | None:
    """Call the LLM with a JSON-oriented system prompt and parse the result.

    Uses ``_SYSTEM_JSON`` as default system prompt to maximise the chance
    of getting valid JSON from small models.

    Returns
    -------
    dict or None
        Parsed JSON dict, or ``None`` if extraction failed.
    """
    effective_system = system or _SYSTEM_JSON

    raw = call_llm(
        messages,
        system=effective_system,
        temperature=temperature,
        num_ctx=num_ctx,
        metadata=metadata,
    )
    return extract_json(raw)
