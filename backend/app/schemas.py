"""Pydantic request models with validation."""
from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator


class DemoLoginRequest(BaseModel):
    role: Literal["senior", "caregiver"] = "senior"
    user_id: str | None = None
    email: EmailStr | None = None
    language: Literal["en", "te", "hi"] | None = None


class GoogleLoginRequest(BaseModel):
    credential: str = Field(min_length=20, max_length=5000)


class ProfileUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    language: Literal["en", "te", "hi"] | None = None
    phone: str | None = Field(default=None, max_length=30)
    accessibility: dict | None = None


class ClaimCreateRequest(BaseModel):
    language: Literal["en", "te", "hi"] = "en"
    transcript: str | None = Field(default=None, max_length=4000)
    claimant_name: str | None = Field(default=None, max_length=120)
    hospital_name: str | None = Field(default=None, max_length=200)
    admission_date: date | None = None
    discharge_date: date | None = None
    bill_amount: float | None = Field(default=None, ge=0, le=100_000_000)
    policy_number: str | None = Field(default=None, max_length=80)
    treatment_summary: str | None = Field(default=None, max_length=2000)
    source: Literal["voice", "guided", "seed"] = "voice"
    confirm: bool = False

    @model_validator(mode="after")
    def check_dates(self):
        if self.admission_date and self.discharge_date:
            if self.discharge_date < self.admission_date:
                raise ValueError("The discharge date cannot be before the admission date.")
        return self


class ClaimUpdateRequest(BaseModel):
    claimant_name: str | None = Field(default=None, max_length=120)
    policy_number: str | None = Field(default=None, max_length=80)
    insurer_name: str | None = Field(default=None, max_length=160)
    hospital_name: str | None = Field(default=None, max_length=200)
    admission_date: date | None = None
    discharge_date: date | None = None
    bill_number: str | None = Field(default=None, max_length=80)
    bill_amount: float | None = Field(default=None, ge=0, le=100_000_000)
    diagnosis: str | None = Field(default=None, max_length=240)
    treatment_summary: str | None = Field(default=None, max_length=2000)
    language: Literal["en", "te", "hi"] | None = None

    @model_validator(mode="after")
    def check_dates(self):
        if self.admission_date and self.discharge_date:
            if self.discharge_date < self.admission_date:
                raise ValueError("The discharge date cannot be before the admission date.")
        return self


class FieldConfirmRequest(BaseModel):
    value: str | None = Field(default=None, max_length=500)
    confirm: bool = True


class PolicyQuestionRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    language: Literal["en", "te", "hi"] = "en"


class InviteCaregiverRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    relationship_label: str = Field(default="Daughter", max_length=60)
    permissions: list[str] = Field(default_factory=list)
    consent: bool = False

    @field_validator("permissions")
    @classmethod
    def dedupe_permissions(cls, value: list[str]) -> list[str]:
        return list(dict.fromkeys(value))


class PermissionUpdateRequest(BaseModel):
    permissions: list[str] | None = None
    status: Literal["active", "revoked", "pending"] | None = None


class ApproveCaregiverRequest(BaseModel):
    otp: str = Field(min_length=4, max_length=8)


class ClaimPackRequest(BaseModel):
    confirm: bool = False
    language: Literal["en", "te", "hi"] = "en"
