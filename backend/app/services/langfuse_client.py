"""
Langfuse monitoring integration — LEGACY MODULE.

Tracing is now handled automatically by litellm's built-in Langfuse
callback (configured in ``app.agent.llm``).  Each ``call_llm()`` /
``call_llm_json()`` invocation accepts an optional ``metadata`` dict
that controls trace grouping (trace_id, generation_name, etc.).

This file is kept for reference only and is NOT imported anywhere.
"""
