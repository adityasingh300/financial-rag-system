"""Pydantic v2 request and response schemas."""

from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field


class DocumentUploadResponse(BaseModel):
    id: int
    filename: str
    file_type: str
    num_chunks: int
    message: str


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, description="User query for the financial agents")
    session_id: Optional[str] = "default"


class ChatResponse(BaseModel):
    response: str
    session_id: str
    agent_used: str
    sources: List[str] = Field(default_factory=list)


class DocumentInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    file_type: str
    num_chunks: int
    uploaded_at: datetime
