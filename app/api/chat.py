from typing import List, Literal
from http.client import HTTPException
from fastapi import APIRouter
from pydantic import BaseModel
from app.services.rag import rag

router = APIRouter()


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    query: str
    n_results: int = 6
    history: List[ChatMessage] = []


class ChatResponse(BaseModel):
    answer: str


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    if not request.query or not request.query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty.")

    answer = await rag.answer(
        request.query, [m.model_dump() for m in request.history], request.n_results
    )
    return ChatResponse(answer=answer)
