from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_optional_user
from app.chatbot.agent import (
    create_conversation,
    delete_conversation,
    get_conversation_detail,
    list_conversations,
    send_chat_message,
)
from app.database import get_db
from app.models.user import User
from app.schemas.chat import (
    ChatConversationDetail,
    ChatConversationOut,
    ChatMessageOut,
    ChatMessageRequest,
)

router = APIRouter(prefix="/chat", tags=["ClimateBot"])


class ConversationCreateBody(BaseModel):
    title: str = "New ClimateBot chat"


@router.post(
    "/conversations",
    response_model=ChatConversationOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_conv(
    payload: ConversationCreateBody | None = None,
    user: User | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
) -> ChatConversationOut:
    title = payload.title if payload else "New ClimateBot chat"
    return await create_conversation(db, title=title, user_id=user.id if user else None)


@router.get("/conversations", response_model=List[ChatConversationOut])
async def list_convs(
    user: User | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
) -> List[ChatConversationOut]:
    return await list_conversations(db, user_id=user.id if user else None)


@router.get("/conversations/{conversation_id}", response_model=ChatConversationDetail)
async def get_conv(
    conversation_id: str,
    db: AsyncSession = Depends(get_db),
) -> ChatConversationDetail:
    detail = await get_conversation_detail(db, conversation_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return detail


@router.post("/conversations/{conversation_id}/messages", response_model=ChatMessageOut)
async def post_message(
    conversation_id: str,
    payload: ChatMessageRequest,
    user: User | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
) -> ChatMessageOut:
    return await send_chat_message(
        db, conversation_id, payload, user_id=user.id if user else None
    )


@router.delete("/conversations/{conversation_id}")
async def remove_conv(
    conversation_id: str, db: AsyncSession = Depends(get_db)
) -> dict:
    ok = await delete_conversation(db, conversation_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return {"deleted": True, "id": conversation_id}
