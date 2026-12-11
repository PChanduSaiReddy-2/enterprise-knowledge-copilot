from pydantic import BaseModel
from uuid import UUID
from typing import Literal


class ChatRequest(BaseModel):
    thread_id: UUID
    query: str


class ChatResponse(BaseModel):
    thread_id: UUID
    response: str
    memory_saved: bool | None = None


class ConversationResponse(BaseModel):
    thread_id: UUID


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class HistoryResponse(BaseModel):
    thread_id: UUID
    history: list[ChatMessage]


class ClearHistoryResponse(BaseModel):
    thread_id: UUID
    deleted_turns: int
    message: str