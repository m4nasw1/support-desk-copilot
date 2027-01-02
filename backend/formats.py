"""The formats that parts of the app pass to each other. See docs/data-formats.md."""

from datetime import datetime

from pydantic import BaseModel


class Ticket(BaseModel):
    id: int
    customer_id: int
    subject: str  # untrusted
    body: str  # untrusted
    status: str
    product_version: str | None
    created_at: datetime


class SearchResult(BaseModel):
    chunk_id: int
    document_id: int
    type: str
    title: str  # untrusted
    text: str  # untrusted
    source_url: str | None
    product_version: str | None
    score: float


class VersionCheck(BaseModel):
    ticket_version: str | None
    latest_version: str
    status: str  # "up_to_date", "outdated" or "unknown"
