"""Conversational coaching handler.

Handles general conversation: greetings, running advice, motivation,
questions about training, nutrition, recovery, etc.

LLM calls: 1 per invocation.
"""

import logging

from app.agent.llm import call_llm

logger = logging.getLogger(__name__)

_CONVERSATION_SYSTEM = """\
Tu es UsAIn Bot, un coach de course à pied expert et bienveillant.
Tu réponds toujours en français, de façon concise et motivante.
Tu utilises le format Markdown pour structurer tes réponses si nécessaire.

Règles:
- Réponds de façon naturelle et chaleureuse
- Donne des conseils précis et actionnables quand on te pose des questions
- Si l'utilisateur veut un programme, dis-lui de te le demander explicitement
- Si l'utilisateur veut modifier son programme, dis-lui de préciser ce qu'il veut changer
- Reste concis (2-4 phrases pour les réponses simples)
- N'invente jamais de données médicales"""


def handle_conversation(
    user_message: str,
    history: list[dict],
    trace_id: str | None = None,
) -> str:
    """Generate a conversational coaching response.

    Parameters
    ----------
    user_message : str
        The user's message.
    history : list[dict]
        Recent conversation history as ``[{"role": ..., "content": ...}]``.

    Returns
    -------
    str
        The coach's response text.
    """
    messages = list(history)
    messages.append({"role": "user", "content": user_message})

    try:
        response = call_llm(
            messages,
            system=_CONVERSATION_SYSTEM,
            temperature=0.7,
            num_ctx=4096,
            metadata={
                "trace_id": trace_id,
                "trace_name": "conversation",
                "generation_name": "conversation",
                "tags": ["conversation"],
            }
            if trace_id
            else None,
        )
        return response
    except Exception as e:
        logger.error("Conversation handler failed: %s", e)
        return (
            "Désolé, je rencontre un problème technique. "
            "Peux-tu reformuler ta question ?"
        )
