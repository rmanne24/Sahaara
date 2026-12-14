"""Database models.

UUID string primary keys keep the schema portable between PostgreSQL and the
SQLite database used by the local demo. All timestamps are stored in UTC.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def new_id() -> str:
    return str(uuid.uuid4())


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    full_name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    role: Mapped[str] = mapped_column(String(20), default="senior")  # senior | caregiver
    language: Mapped[str] = mapped_column(String(8), default="en")  # en | te | hi
    phone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    auth_provider: Mapped[str] = mapped_column(String(20), default="demo")  # demo | google
    google_sub: Mapped[str | None] = mapped_column(
        String(255), unique=True, nullable=True, index=True
    )
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True)
    accessibility: Mapped[dict] = mapped_column(JSON, default=dict)

    claims: Mapped[list[Claim]] = relationship(
        back_populates="senior", foreign_keys="Claim.senior_id"
    )
    sessions: Mapped[list[UserSession]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class UserSession(Base):
    """Server-side session record enabling immediate token revocation on logout."""

    __tablename__ = "user_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    provider: Mapped[str] = mapped_column(String(20), default="demo")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    user: Mapped[User] = relationship(back_populates="sessions")


class Claim(Base, TimestampMixin):
    __tablename__ = "claims"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    reference: Mapped[str] = mapped_column(String(24), unique=True, index=True)
    senior_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)

    title: Mapped[str] = mapped_column(String(200), default="Hospital reimbursement claim")
    status: Mapped[str] = mapped_column(String(30), default="draft")
    # draft | in_progress | ready_for_review | pack_generated
    stage: Mapped[int] = mapped_column(Integer, default=1)

    claimant_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    policy_number: Mapped[str | None] = mapped_column(String(80), nullable=True)
    insurer_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    hospital_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    admission_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    discharge_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    bill_number: Mapped[str | None] = mapped_column(String(80), nullable=True)
    bill_amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    treatment_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    diagnosis: Mapped[str | None] = mapped_column(String(240), nullable=True)
    language: Mapped[str] = mapped_column(String(8), default="en")
    intent_transcript: Mapped[str | None] = mapped_column(Text, nullable=True)
    source: Mapped[str] = mapped_column(String(30), default="voice")  # voice | guided | seed
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    senior: Mapped[User] = relationship(back_populates="claims", foreign_keys=[senior_id])
    documents: Mapped[list[Document]] = relationship(
        back_populates="claim", cascade="all, delete-orphan"
    )
    fields: Mapped[list[ExtractedField]] = relationship(
        back_populates="claim", cascade="all, delete-orphan"
    )
    caregiver_links: Mapped[list[CaregiverPermission]] = relationship(
        back_populates="claim", cascade="all, delete-orphan"
    )
    activity: Mapped[list[ActivityEvent]] = relationship(
        back_populates="claim", cascade="all, delete-orphan"
    )
    policy_clauses: Mapped[list[PolicyClause]] = relationship(
        back_populates="claim", cascade="all, delete-orphan"
    )
    packs: Mapped[list[ClaimPackVersion]] = relationship(
        back_populates="claim", cascade="all, delete-orphan"
    )


class Document(Base, TimestampMixin):
    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    claim_id: Mapped[str] = mapped_column(ForeignKey("claims.id", ondelete="CASCADE"), index=True)
    uploaded_by_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    uploaded_by_role: Mapped[str] = mapped_column(String(20), default="senior")

    doc_type: Mapped[str] = mapped_column(String(40), default="other")
    # policy | discharge_summary | hospital_bill | prescription |
    # investigation_report | bank_details | other
    original_filename: Mapped[str] = mapped_column(String(255))
    stored_path: Mapped[str] = mapped_column(String(500))
    mime_type: Mapped[str] = mapped_column(String(80))
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)

    status: Mapped[str] = mapped_column(String(24), default="uploaded")
    # uploaded | processing | processed | failed
    processing_message: Mapped[str | None] = mapped_column(String(300), nullable=True)
    quality: Mapped[str] = mapped_column(String(20), default="good")  # good | low | unreadable
    ocr_confidence: Mapped[float] = mapped_column(Float, default=0.0)
    text_content: Mapped[str | None] = mapped_column(Text, nullable=True)
    page_count: Mapped[int] = mapped_column(Integer, default=1)
    extraction_mode: Mapped[str] = mapped_column(String(24), default="demo")
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False)

    claim: Mapped[Claim] = relationship(back_populates="documents")
    fields: Mapped[list[ExtractedField]] = relationship(
        back_populates="document", cascade="all, delete-orphan"
    )


class ExtractedField(Base, TimestampMixin):
    __tablename__ = "extracted_fields"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    claim_id: Mapped[str] = mapped_column(ForeignKey("claims.id", ondelete="CASCADE"), index=True)
    document_id: Mapped[str] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    field_name: Mapped[str] = mapped_column(String(60), index=True)
    value: Mapped[str] = mapped_column(String(500))
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    source_page: Mapped[int] = mapped_column(Integer, default=1)
    source_quote: Mapped[str | None] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="extracted")
    # extracted | needs_verification | confirmed | rejected
    extractor: Mapped[str] = mapped_column(String(40), default="rule_based")

    document: Mapped[Document] = relationship(back_populates="fields")
    claim: Mapped[Claim] = relationship(back_populates="fields")


class PolicyClause(Base, TimestampMixin):
    __tablename__ = "policy_clauses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    claim_id: Mapped[str] = mapped_column(ForeignKey("claims.id", ondelete="CASCADE"), index=True)
    document_id: Mapped[str | None] = mapped_column(
        ForeignKey("documents.id", ondelete="SET NULL"), nullable=True, index=True
    )
    section: Mapped[str] = mapped_column(String(30))
    heading: Mapped[str] = mapped_column(String(200))
    text: Mapped[str] = mapped_column(Text)
    page: Mapped[int] = mapped_column(Integer, default=1)
    clause_type: Mapped[str] = mapped_column(String(30), default="general")
    # coverage | exclusion | waiting_period | limit | documents_required | condition | general
    source: Mapped[str] = mapped_column(String(24), default="seed_template")
    # parsed_pdf | seed_template
    keywords: Mapped[str] = mapped_column(String(400), default="")
    simple_explanation: Mapped[dict] = mapped_column(JSON, default=dict)
    embedding: Mapped[list | None] = mapped_column(JSON, nullable=True)

    claim: Mapped[Claim] = relationship(back_populates="policy_clauses")


class CaregiverPermission(Base, TimestampMixin):
    __tablename__ = "caregiver_permissions"
    __table_args__ = (UniqueConstraint("claim_id", "caregiver_id", name="uq_claim_caregiver"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    claim_id: Mapped[str] = mapped_column(ForeignKey("claims.id", ondelete="CASCADE"), index=True)
    caregiver_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    invited_name: Mapped[str] = mapped_column(String(120))
    invited_email: Mapped[str] = mapped_column(String(255), index=True)
    relationship_label: Mapped[str] = mapped_column(String(60), default="Daughter")
    status: Mapped[str] = mapped_column(String(24), default="pending")
    # pending | active | revoked
    permissions: Mapped[list] = mapped_column(JSON, default=list)
    otp_code: Mapped[str | None] = mapped_column(String(12), nullable=True)
    consent_given_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    invited_by_id: Mapped[str] = mapped_column(ForeignKey("users.id"))

    claim: Mapped[Claim] = relationship(back_populates="caregiver_links")


class ActivityEvent(Base):
    __tablename__ = "activity_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    claim_id: Mapped[str] = mapped_column(ForeignKey("claims.id", ondelete="CASCADE"), index=True)
    actor_type: Mapped[str] = mapped_column(String(20), default="system")
    # senior | caregiver | system | ai
    actor_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    actor_name: Mapped[str] = mapped_column(String(120), default="Sahaara")
    event_type: Mapped[str] = mapped_column(String(60))
    message: Mapped[str] = mapped_column(String(400))
    message_key: Mapped[str | None] = mapped_column(String(80), nullable=True)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True
    )

    claim: Mapped[Claim] = relationship(back_populates="activity")


class ClaimPackVersion(Base, TimestampMixin):
    __tablename__ = "claim_pack_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    claim_id: Mapped[str] = mapped_column(ForeignKey("claims.id", ondelete="CASCADE"), index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(24), default="draft")
    file_path: Mapped[str] = mapped_column(String(500))
    readiness_score: Mapped[float] = mapped_column(Float, default=0.0)
    readiness_breakdown: Mapped[dict] = mapped_column(JSON, default=dict)
    summary: Mapped[dict] = mapped_column(JSON, default=dict)
    generated_by_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    disclaimer: Mapped[str] = mapped_column(
        String(200), default="DRAFT — FOR HUMAN REVIEW — NOT SUBMITTED TO INSURER"
    )

    claim: Mapped[Claim] = relationship(back_populates="packs")


class AssistantExchange(Base, TimestampMixin):
    """Stores policy Q&A so answers stay auditable and citable."""

    __tablename__ = "assistant_exchanges"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    claim_id: Mapped[str] = mapped_column(ForeignKey("claims.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(Text)
    language: Mapped[str] = mapped_column(String(8), default="en")
    citations: Mapped[list] = mapped_column(JSON, default=list)
    grounded: Mapped[bool] = mapped_column(Boolean, default=True)
    provider: Mapped[str] = mapped_column(String(40), default="demo")
