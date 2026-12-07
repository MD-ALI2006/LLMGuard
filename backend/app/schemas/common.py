from datetime import datetime
from typing import Any, Dict, Optional
from pydantic import BaseModel, Field


class SubsystemStatus(BaseModel):
    name: str
    configured: bool
    ready: bool
    status: str
    detail: str


class HealthResponse(BaseModel):
    status: str = Field(..., examples=["ok"])
    app_name: str
    app_version: str
    environment: str
    database: str
    timestamp: datetime
    subsystems: Dict[str, SubsystemStatus]


class ErrorResponse(BaseModel):
    error: str
    detail: Any
    subsystem: Optional[str] = None
    path: Optional[str] = None
