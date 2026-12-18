from typing import Literal, Optional
from pydantic import BaseModel, Field


class Lead(BaseModel):
    """One incoming message, cleaned up so every source looks the same."""
    event_id: str
    source: Literal["instagram", "website"]
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    instagram_handle: Optional[str] = None
    message: str = ""
    received_at: str


class Qualification(BaseModel):
    """What the AI pulls out of the lead's message."""
    need: Optional[str] = None
    need_clarity: Literal["clear", "vague", "none"] = "none"
    in_scope: bool = True
    budget_inr: Optional[float] = None
    timeline_days: Optional[int] = None
    decision_maker: Literal["yes", "partial", "unknown"] = "unknown"
    company: Optional[str] = None
    location: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    lead_type: Literal["prospect", "student", "job_seeker", "spam", "browsing", "other"] = "prospect"
    sensitive: Literal["none", "complaint", "legal_threat", "abusive", "wants_human"] = "none"
    opt_out: bool = False
    language: str = "en"
    missing: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0.5, ge=0, le=1)
