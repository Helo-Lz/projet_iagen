"""WebSocket chat endpoint with router-based AI dispatch and step streaming.

Replaces the old smolagents ToolCallingAgent with a Python-orchestrated
pipeline:  Router (LLM) → Handler (1-4 LLM calls).

For long-running handlers (create_program), intermediate progress steps
are streamed to the client via ``{"type": "step", ...}`` WebSocket
messages so the user can follow the AI's reasoning in real time.
"""

import asyncio
import json
import logging
import queue
import uuid

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.agent.router import classify_intent
from app.agent.handlers.conversation import handle_conversation
from app.agent.handlers.create_program import handle_create_program
from app.agent.handlers.modify_program import handle_modify_program
from app.agent.handlers.weather_advice import handle_weather_advice
from app.database import SessionLocal
from app.models import ChatMessage, TrainingProgram

logger = logging.getLogger(__name__)
router = APIRouter()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _load_history(db, user_id: int, limit: int = 6) -> list[dict]:
    """Load recent chat history as a list of role/content dicts.

    Returns the most recent *limit* messages in chronological order.
    """
    messages = (
        db.query(ChatMessage)
        .filter(ChatMessage.user_id == user_id)
        .order_by(ChatMessage.created_at.desc())
        .limit(limit)
        .all()
    )
    messages.reverse()
    return [
        {
            "role": "user" if m.role == "user" else "assistant",
            "content": m.content,
        }
        for m in messages
    ]


def _has_active_program(db, user_id: int) -> bool:
    """Check whether the user has an active training program."""
    return (
        db.query(TrainingProgram)
        .filter(
            TrainingProgram.user_id == user_id,
            TrainingProgram.status == "active",
        )
        .first()
        is not None
    )


def _dispatch(
    intent: str,
    user_id: int,
    user_message: str,
    history: list[dict],
    step_queue: queue.Queue | None = None,
    trace_id: str | None = None,
) -> str:
    """Dispatch to the correct handler based on classified intent.

    This function runs in a thread (called via ``asyncio.to_thread``).
    For create_program, a ``step_queue`` is passed to stream intermediate
    progress to the WebSocket client.

    ``trace_id`` is forwarded to each handler so that all LLM calls
    for a single user message are grouped under the same Langfuse trace.
    """
    logger.info("Dispatching intent '%s' for user %d", intent, user_id)

    # Build a callback that puts step messages into the queue
    step_callback = None
    if step_queue is not None:
        step_callback = lambda msg: step_queue.put(msg)

    if intent == "create_program":
        return handle_create_program(
            user_id, step_callback=step_callback, trace_id=trace_id
        )
    elif intent == "modify_program":
        return handle_modify_program(user_id, user_message, history, trace_id=trace_id)
    elif intent == "weather":
        return handle_weather_advice(user_id, user_message, history, trace_id=trace_id)
    else:
        # Default: conversation
        return handle_conversation(user_message, history, trace_id=trace_id)


# ---------------------------------------------------------------------------
# WebSocket endpoint
# ---------------------------------------------------------------------------


@router.websocket("/chat/{user_id}")
async def chat_websocket(websocket: WebSocket, user_id: int):
    """WebSocket endpoint for real-time chat with the AI coach.

    Streams intermediate step messages for long-running handlers
    (e.g. create_program) so the user sees progress in real time.
    """
    await websocket.accept()
    db = SessionLocal()

    try:
        while True:
            # Receive message from client
            data = await websocket.receive_text()
            message_data = json.loads(data)
            user_message = message_data.get("message", "")

            # Persist user message
            db_msg = ChatMessage(user_id=user_id, role="user", content=user_message)
            db.add(db_msg)
            db.commit()

            # Send typing indicator
            await websocket.send_json({"type": "typing", "content": ""})

            # Generate a unique trace ID for Langfuse (groups all LLM
            # calls triggered by this single user message).
            trace_id = str(uuid.uuid4())

            # Load fresh history and program state each turn
            history = _load_history(db, user_id, limit=6)
            has_program = _has_active_program(db, user_id)

            # Step 1: Classify intent (LLM call via thread)
            intent = await asyncio.to_thread(
                classify_intent,
                user_message,
                has_active_program=has_program,
                trace_id=trace_id,
            )

            logger.info(
                "User %d message: '%s' → intent: '%s' (trace %s)",
                user_id,
                user_message[:80],
                intent,
                trace_id[:8],
            )

            # Step 2: Dispatch to handler with step streaming
            step_q: queue.Queue = queue.Queue()

            # Launch handler in background task
            handler_task = asyncio.create_task(
                asyncio.to_thread(
                    _dispatch,
                    intent,
                    user_id,
                    user_message,
                    history,
                    step_q,
                    trace_id,
                )
            )

            # Poll the queue for step updates while handler runs
            while not handler_task.done():
                try:
                    step_msg = step_q.get_nowait()
                    await websocket.send_json({"type": "step", "content": step_msg})
                except queue.Empty:
                    # No step available yet, wait a bit
                    await asyncio.sleep(0.3)

            # Drain any remaining step messages
            while not step_q.empty():
                step_msg = step_q.get_nowait()
                await websocket.send_json({"type": "step", "content": step_msg})

            # Get the final response
            response_text = await handler_task

            # Persist assistant message
            db_msg = ChatMessage(
                user_id=user_id, role="assistant", content=response_text
            )
            db.add(db_msg)
            db.commit()

            # Send final response back to client
            await websocket.send_json(
                {"type": "message", "content": response_text, "role": "assistant"}
            )

    except WebSocketDisconnect:
        logger.info("User %d disconnected from chat", user_id)
    except Exception as e:
        logger.error("Chat error for user %d: %s", user_id, e)
        try:
            await websocket.send_json({"type": "error", "content": str(e)})
        except Exception:
            pass
    finally:
        db.close()


# ---------------------------------------------------------------------------
# HTTP fallback
# ---------------------------------------------------------------------------


@router.get("/chat/history/{user_id}")
def get_chat_history(user_id: int, limit: int = 50):
    """Get recent chat history for a user (HTTP fallback)."""
    db = SessionLocal()
    try:
        messages = (
            db.query(ChatMessage)
            .filter(ChatMessage.user_id == user_id)
            .order_by(ChatMessage.created_at.desc())
            .limit(limit)
            .all()
        )
        messages.reverse()
        return [
            {"role": m.role, "content": m.content, "created_at": str(m.created_at)}
            for m in messages
        ]
    finally:
        db.close()


@router.delete("/chat/history/{user_id}")
def delete_chat_history(user_id: int):
    """Delete all chat messages for a user."""
    db = SessionLocal()
    try:
        count = (
            db.query(ChatMessage)
            .filter(ChatMessage.user_id == user_id)
            .delete(synchronize_session=False)
        )
        db.commit()
        return {"detail": f"Deleted {count} message(s)"}
    finally:
        db.close()
