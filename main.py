from __future__ import annotations

from typing import Dict, List, Literal

from fastapi import FastAPI
from pydantic import BaseModel, Field

from shl_agent.agent import chat


class Message(BaseModel):
    role: Literal["user", "assistant", "system"]
    content: str


class ChatRequest(BaseModel):
    messages: List[Message] = Field(default_factory=list)


class Recommendation(BaseModel):
    name: str
    url: str
    test_type: str


class ChatResponse(BaseModel):
    reply: str
    recommendations: List[Recommendation]
    end_of_conversation: bool


app = FastAPI(title="SHL Assessment Recommendation Agent", version="1.0.0")


@app.get("/health")
def health() -> Dict[str, str]:
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse)
def chat_endpoint(request: ChatRequest) -> ChatResponse:
    result = chat([message.dict() for message in request.messages])
    return ChatResponse(
        reply=result.reply,
        recommendations=result.recommendations,
        end_of_conversation=result.end_of_conversation,
    )
