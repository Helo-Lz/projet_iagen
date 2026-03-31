"""Intent router — classifies user messages into action categories.

Uses a single focused LLM call (temperature=0.1) to determine which
handler should process the message.  Falls back to "conversation" on
any ambiguity.

LLM calls: 1 per user message.
"""

import logging

from app.agent.llm import call_llm

logger = logging.getLogger(__name__)

# All valid intents the router can return
VALID_INTENTS = {"conversation", "create_program", "modify_program", "weather"}

_ROUTER_SYSTEM = (
    "Tu es un classificateur d'intention pour un chatbot de course à pied. "
    "Réponds avec UN SEUL mot parmi: conversation, create_program, modify_program, weather. "
    "Rien d'autre."
)

_ROUTER_PROMPT_TEMPLATE = """\
Message de l'utilisateur: "{message}"

L'utilisateur a un programme actif: {has_program}

Règles:
- "create_program" si l'utilisateur veut un NOUVEAU programme d'entraînement
- "modify_program" si l'utilisateur veut MODIFIER, AJUSTER ou ADAPTER son programme existant
- "weather" si l'utilisateur demande la MÉTÉO ou les conditions pour courir
- "conversation" pour tout le reste (questions, salutations, conseils, etc.)

Intention:"""


def classify_intent(
    user_message: str, *, has_active_program: bool, trace_id: str | None = None
) -> str:
    """Classify the user's message into an intent category.

    Parameters
    ----------
    user_message : str
        The raw message from the user.
    has_active_program : bool
        Whether the user currently has an active training program.

    Returns
    -------
    str
        One of ``"conversation"``, ``"create_program"``,
        ``"modify_program"``, or ``"weather"``.
    """
    prompt = _ROUTER_PROMPT_TEMPLATE.format(
        message=user_message,
        has_program="oui" if has_active_program else "non",
    )

    try:
        raw = call_llm(
            [{"role": "user", "content": prompt}],
            system=_ROUTER_SYSTEM,
            temperature=0.1,
            num_ctx=2048,
            metadata={
                "trace_id": trace_id,
                "trace_name": "chat_turn",
                "generation_name": "router",
                "tags": ["router"],
            }
            if trace_id
            else None,
        )

        # Extract the intent word (take first word, lowercase, strip punctuation)
        intent = raw.strip().lower().split()[0].strip(".,;:!?\"'")
        logger.info("Router classified intent: '%s' (raw: '%s')", intent, raw[:80])

        if intent not in VALID_INTENTS:
            logger.warning("Unknown intent '%s', falling back to conversation", intent)
            return "conversation"

        # Guard: can't modify a program that doesn't exist
        if intent == "modify_program" and not has_active_program:
            logger.info("modify_program requested but no active program, fallback")
            return "conversation"

        return intent

    except Exception as e:
        logger.error("Router LLM call failed: %s", e)
        return "conversation"
