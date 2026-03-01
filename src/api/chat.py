import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.database import get_db
from src.llm.provider import chat, clear_conversation
from src.schemas.schemas import ChatRequest, ChatResponse

router = APIRouter(prefix="/api", tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
async def chat_endpoint(body: ChatRequest, db: AsyncSession = Depends(get_db)):
    """Natural language chat interface — the primary way to interact with the calendar."""
    conversation_id = body.conversation_id or str(uuid.uuid4())

    reply = await chat(
        message=body.message,
        family_id=body.family_id,
        conversation_id=conversation_id,
        db=db,
    )

    return ChatResponse(
        reply=reply,
        conversation_id=conversation_id,
    )


@router.delete("/chat/{conversation_id}")
async def clear_chat(conversation_id: str):
    """Clear conversation history to start fresh."""
    clear_conversation(conversation_id)
    return {"ok": True}
