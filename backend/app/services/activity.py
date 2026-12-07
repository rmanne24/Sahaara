"""Audit trail helper. Every state change writes an activity event."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from app.models import ActivityEvent, Claim, User, utcnow


def log_event(
    db: Session,
    claim: Claim,
    event_type: str,
    message: str,
    actor_type: str = "system",
    actor: User | None = None,
    actor_name: str | None = None,
    message_key: str | None = None,
    metadata: dict | None = None,
    created_at: datetime | None = None,
) -> ActivityEvent:
    if actor is not None:
        actor_id = actor.id
        actor_name = actor_name or actor.full_name
        actor_type = "senior" if actor.role == "senior" else "caregiver"
    else:
        actor_id = None
        actor_name = actor_name or ("Sahaara" if actor_type == "ai" else "System")

    event = ActivityEvent(
        claim_id=claim.id,
        actor_type=actor_type,
        actor_id=actor_id,
        actor_name=actor_name,
        event_type=event_type,
        message=message[:400],
        message_key=message_key,
        metadata_json=metadata or {},
        created_at=created_at or utcnow(),
    )
    db.add(event)
    return event
