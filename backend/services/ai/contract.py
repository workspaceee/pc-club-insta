"""Structured result contract returned by the model (spec §5.4). The backend
validates every field; nothing here grants the model permission to act."""
import json
import re
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

Intent = Literal["booking", "booking_manage", "availability", "price", "business_question", "complaint", "human_request",
                 "greeting", "thanks", "late", "offtopic", "abuse", "other"]
Action = Literal["reply", "ask_clarification", "check_availability", "create_booking", "handoff", "late_notice",
                 "cancel_booking", "modify_booking", "booking_info", "availability_info", "price_quote", "close"]


class Extracted(BaseModel):
    category: Optional[str] = None       # category id from the provided list
    quantity: Optional[int] = None
    date: Optional[str] = None           # YYYY-MM-DD, only if the client stated/implied it explicitly
    start_time: Optional[str] = None     # HH:MM
    duration_minutes: Optional[int] = None
    customer_name: Optional[str] = None  # only if the client introduced himself in the chat
    customer_phone: Optional[str] = None  # only if the client wrote a phone number
    end_time: Optional[str] = None       # HH:MM — "продлите до 2 ночи", "до 23:00" when changing a booking
    extend_minutes: Optional[int] = None  # "продлите на час" = 60

    @field_validator("customer_name", "customer_phone", mode="before")
    @classmethod
    def _short(cls, v):
        if v in (None, "", "null") or not isinstance(v, (str, int)):
            return None
        v = str(v).strip()
        return v[:80] or None

    @field_validator("date")
    @classmethod
    def _date(cls, v):
        return v if v and re.fullmatch(r"\d{4}-\d{2}-\d{2}", v) else None

    @field_validator("start_time", "end_time")
    @classmethod
    def _time(cls, v):
        if not v:
            return None
        m = re.fullmatch(r"(\d{1,2})[:.](\d{2})", v.strip())
        if not m or int(m.group(1)) > 23 or int(m.group(2)) > 59:
            return None
        return f"{int(m.group(1)):02d}:{m.group(2)}"

    @field_validator("quantity", "duration_minutes", "extend_minutes", mode="before")
    @classmethod
    def _ints(cls, v):
        if v in (None, "", "null"):
            return None
        try:
            v = int(float(v))
        except (TypeError, ValueError):
            return None
        return v if v > 0 else None


class AIResult(BaseModel):
    intent: Intent = "other"
    confidence: float = Field(0.0, ge=0, le=1)
    extracted: Extracted = Field(default_factory=Extracted)
    action: Action = "reply"
    answer_found: bool = False
    sources: list[str] = Field(default_factory=list)
    customer_agrees: bool = False
    handoff_required: bool = False
    handoff_reason: Optional[str] = None
    reply_draft: str = ""
    late_minutes: Optional[int] = None      # client says they will be late by N minutes ("буду через 20 минут")
    existing_booking: Optional[str] = None  # "replace" | "add" — only when the dialog already has an active booking
    booking_ref: Optional[int] = None       # 1-based number of the booking in АКТИВНЫЕ БРОНИ the client refers to
    side_answer: str = ""                   # short answer (from DATA only) to an extra question asked next to a booking
    reply_language: Optional[str] = None    # language of reply_draft ("Lithuanian")
    language_request: Optional[str] = None  # client explicitly asked to switch to this language

    @field_validator("reply_language", "language_request", mode="before")
    @classmethod
    def _lang(cls, v):
        if not isinstance(v, str):
            return None
        v = v.strip().strip(".")
        return v[:30] if v and v.lower() not in ("null", "none", "") else None

    @field_validator("intent", mode="before")
    @classmethod
    def _intent(cls, v):
        return v if v in Intent.__args__ else "other"

    @field_validator("action", mode="before")
    @classmethod
    def _action(cls, v):
        return v if v in Action.__args__ else "reply"

    @field_validator("booking_ref", mode="before")
    @classmethod
    def _ref(cls, v):
        try:
            n = int(float(v))
        except (TypeError, ValueError):
            return None
        return n if 0 < n <= 20 else None

    @field_validator("side_answer", "reply_draft", mode="before")
    @classmethod
    def _txt(cls, v):
        return v.strip() if isinstance(v, str) else ""

    @field_validator("late_minutes", mode="before")
    @classmethod
    def _late(cls, v):
        try:
            n = int(float(v))
        except (TypeError, ValueError):
            return None
        return n if 0 < n <= 24 * 60 else None

    @field_validator("existing_booking", mode="before")
    @classmethod
    def _existing(cls, v):
        return v if v in ("replace", "add") else None

    @field_validator("confidence", mode="before")
    @classmethod
    def _conf(cls, v):
        try:
            return min(1.0, max(0.0, float(v)))
        except (TypeError, ValueError):
            return 0.0


def parse_result(raw: str) -> AIResult:
    text = (raw or "").strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.S)
    if fence:
        text = fence.group(1)
    else:
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end == -1:
            raise ValueError("no JSON object in model output")
        text = text[start:end + 1]
    data = json.loads(text)
    if isinstance(data.get("intent"), str) and "|" in data["intent"]:
        raise ValueError("model echoed the schema")
    return AIResult.model_validate(data)
