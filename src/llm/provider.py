"""LLM provider abstraction using LiteLLM — supports OpenAI, Anthropic, Ollama, Gemini, Azure, etc."""

import json
import logging
from datetime import datetime, timezone

import litellm
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.agent.prompts import SYSTEM_PROMPT
from src.agent.tools import TOOL_DEFINITIONS, execute_tool
from src.config import settings
from src.models.family import Family, FamilyMember

logger = logging.getLogger(__name__)

# Disable LiteLLM telemetry
litellm.telemetry = False
litellm.drop_params = True  # Drop unsupported params for provider compatibility

# In-memory conversation store (swap for Redis/DB in production)
_conversations: dict[str, list[dict]] = {}

MAX_TOOL_ROUNDS = 10  # Safety limit on tool-calling loops


def _get_model_string() -> str:
    """Build the LiteLLM model identifier from config."""
    provider = settings.llm_provider.lower()
    model = settings.llm_model

    if provider == "ollama":
        return f"ollama/{model}"
    elif provider == "anthropic":
        return f"anthropic/{model}"
    elif provider == "gemini":
        return f"gemini/{model}"
    elif provider == "azure":
        return f"azure/{model}"
    else:
        # OpenAI-compatible (including openai, openrouter, together, etc.)
        return model


async def _build_system_prompt(db: AsyncSession, family_id: str) -> str:
    """Build the system prompt with family context."""
    family = await db.get(Family, family_id)
    family_name = family.name if family else "Unknown Family"

    result = await db.execute(
        select(FamilyMember).where(FamilyMember.family_id == family_id).order_by(FamilyMember.name)
    )
    members = result.scalars().all()
    members_list = ", ".join(f"{m.name} (tz: {m.timezone})" for m in members) or "No members yet"

    return SYSTEM_PROMPT.format(
        current_time=datetime.now(timezone.utc).isoformat(),
        family_name=family_name,
        members_list=members_list,
    )


async def chat(
    message: str,
    family_id: str,
    conversation_id: str,
    db: AsyncSession,
) -> str:
    """
    Run the agent loop: send user message to LLM, execute any tool calls,
    feed results back, repeat until the LLM produces a final text response.
    """
    # Initialize or retrieve conversation history
    if conversation_id not in _conversations:
        system_prompt = await _build_system_prompt(db, family_id)
        _conversations[conversation_id] = [{"role": "system", "content": system_prompt}]

    messages = _conversations[conversation_id]
    messages.append({"role": "user", "content": message})

    model = _get_model_string()

    for _ in range(MAX_TOOL_ROUNDS):
        try:
            response = await litellm.acompletion(
                model=model,
                messages=messages,
                tools=TOOL_DEFINITIONS,
                tool_choice="auto",
                temperature=0.3,
            )
        except Exception as e:
            logger.error("LLM API call failed: %s", e)
            return f"I'm having trouble connecting to the AI service. Error: {e}"

        choice = response.choices[0]
        assistant_message = choice.message

        # Add assistant response to history
        messages.append(assistant_message.model_dump(exclude_none=True))

        # If no tool calls, we have the final response
        if not assistant_message.tool_calls:
            return assistant_message.content or "I'm not sure how to respond to that."

        # Execute each tool call
        for tool_call in assistant_message.tool_calls:
            fn_name = tool_call.function.name
            try:
                fn_args = json.loads(tool_call.function.arguments)
            except json.JSONDecodeError:
                fn_args = {}

            logger.info("Executing tool: %s(%s)", fn_name, fn_args)
            result = await execute_tool(fn_name, fn_args, db, family_id)

            # Add tool result to conversation
            messages.append({
                "role": "tool",
                "tool_call_id": tool_call.id,
                "content": result,
            })

    return "I got stuck in a loop trying to help. Could you rephrase your request?"


def clear_conversation(conversation_id: str) -> None:
    """Clear conversation history."""
    _conversations.pop(conversation_id, None)
