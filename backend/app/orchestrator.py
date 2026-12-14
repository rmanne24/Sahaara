"""Sahaara orchestrator.

Coordinates the specialised services. Permissions, readiness, validation, audit
logging and required-document checklists are deterministic Python; the LLM is only
used for language understanding and explanation.
"""
from __future__ import annotations

import logging
from datetime import date, datetime, timezone
from pathlib import Path

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import (
    AssistantExchange,
    Claim,
    ClaimPackVersion,
    Document,
    ExtractedField,
    PolicyClause,
    User,
)
from app.services import llm, readiness as readiness_service, retrieval, stt
from app.services.activity import log_event
from app.services.extraction import (
    DOC_TYPE_LABELS,
    classify_document,
    detect_entities_with_sie,
    extract_fields,
)
from app.services.next_action import derive_next_action
from app.services.ocr import extract_text
from app.services.pdf import build_claim_pack_pdf
from app.services.policy_content import POLICY_CLAUSES
from app.services.policy_parser import parse_policy_pages
from app.services.sie import sie_client

logger = logging.getLogger("sahaara.orchestrator")

REQUIRED_FIELD_NAMES = (
    "claimant_name",
    "policy_number",
    "hospital_name",
    "admission_date",
    "discharge_date",
    "bill_amount",
    "bill_number",
    "diagnosis",
)
CLAIM_FIELD_ATTRS = {
    "claimant_name": "claimant_name",
    "policy_number": "policy_number",
    "insurer_name": "insurer_name",
    "hospital_name": "hospital_name",
    "admission_date": "admission_date",
    "discharge_date": "discharge_date",
    "bill_number": "bill_number",
    "bill_amount": "bill_amount",
    "diagnosis": "diagnosis",
}


def _next_reference(db: Session) -> str:
    year = datetime.now(timezone.utc).year
    count = db.scalar(select(func.count()).select_from(Claim)) or 0
    return f"SAH-{year}-{count + 1:04d}"


class SahaaraOrchestrator:
    """Single entry point for the claim workflow."""

    # -- voice -------------------------------------------------------------
    def transcribe_voice(
        self,
        content: bytes,
        filename: str,
        language: str | None,
        provider: str | None = None,
    ) -> dict:
        return stt.transcribe_audio(content, filename, language, provider)

    # -- claim creation ----------------------------------------------------
    def create_claim_case(
        self,
        db: Session,
        senior: User,
        *,
        language: str = "en",
        transcript: str | None = None,
        claimant_name: str | None = None,
        hospital_name: str | None = None,
        admission_date: date | None = None,
        discharge_date: date | None = None,
        bill_amount: float | None = None,
        policy_number: str | None = None,
        treatment_summary: str | None = None,
        source: str = "voice",
        confirmed: bool = False,
    ) -> Claim:
        if not confirmed:
            raise ValueError("The claim must be confirmed by the senior before it is created.")

        from app.services.nlu import parse_intake

        intake = parse_intake(transcript) if transcript else {}
        claim = Claim(
            reference=_next_reference(db),
            senior_id=senior.id,
            title="Hospital reimbursement claim",
            status="in_progress",
            stage=1,
            language=language or senior.language,
            intent_transcript=transcript,
            source=source,
            claimant_name=claimant_name or intake.get("claimant_name") or senior.full_name,
            hospital_name=hospital_name or intake.get("hospital_name"),
            discharge_date=discharge_date
            or (date.fromisoformat(intake["discharge_date"]) if intake.get("discharge_date") else None),
            admission_date=admission_date,
            bill_amount=bill_amount,
            policy_number=policy_number,
            treatment_summary=treatment_summary or intake.get("summary"),
            confirmed_at=datetime.now(timezone.utc),
        )
        db.add(claim)
        db.flush()

        log_event(
            db, claim, "claim_created",
            f"{senior.full_name} confirmed a new reimbursement claim.",
            actor=senior, message_key="activity.claim_created",
            metadata={"source": source, "language": claim.language},
        )
        if transcript:
            log_event(
                db, claim, "voice_intake",
                "Voice description recorded for this claim.",
                actor=senior, actor_type="senior", message_key="activity.voice_intake",
                metadata={"transcript": transcript[:500]},
            )
        db.commit()
        self.recalculate(db, claim)
        return claim

    # -- documents ---------------------------------------------------------
    def process_uploaded_documents(
        self, db: Session, claim: Claim, documents: list[Document], actor: User
    ) -> list[Document]:
        for document in documents:
            self.process_document(db, claim, document, actor)
        self.recalculate(db, claim)
        return documents

    def classify_documents(self, text: str, filename: str, declared: str | None) -> tuple[str, float]:
        return classify_document(text, filename, declared)

    def extract_claim_information(
        self, db: Session, claim: Claim, document: Document, text: str, pages: list[str]
    ) -> list[ExtractedField]:
        candidates = extract_fields(text, pages, document.quality)
        # SIE GLiNER assist (never for bank_details; only when configured and grounded)
        if sie_client.is_configured and text and document.doc_type != "bank_details":
            candidates.extend(
                detect_entities_with_sie(
                    text,
                    sie_client,
                    pages=pages,
                    doc_type=document.doc_type,
                )
            )

        protected_fields = {
            f.field_name
            for f in document.fields
            if f.status in {"confirmed", "rejected"}
        }
        for stale in list(document.fields):
            if stale.status not in {"confirmed", "rejected"}:
                db.delete(stale)
        db.flush()

        created: list[ExtractedField] = []
        seen: set[str] = set(protected_fields)
        for candidate in sorted(
            candidates,
            key=lambda c: (c.get("extractor") == "rule_based", c["confidence"]),
            reverse=True,
        ):
            if candidate["field_name"] in seen:
                continue
            seen.add(candidate["field_name"])
            status = "extracted" if candidate["confidence"] >= 0.7 else "needs_verification"
            field = ExtractedField(
                claim_id=claim.id,
                document_id=document.id,
                field_name=candidate["field_name"],
                value=str(candidate["value"])[:500],
                confidence=float(candidate["confidence"]),
                source_page=int(candidate["source_page"]),
                source_quote=(candidate.get("source_quote") or "")[:500],
                status=status,
                extractor=candidate.get("extractor", "rule_based"),
            )
            db.add(field)
            created.append(field)
        return created

    def process_document(self, db: Session, claim: Claim, document: Document, actor: User | None) -> Document:
        document.status = "processing"
        db.commit()

        ocr = extract_text(document.stored_path, document.mime_type, document.original_filename)
        document.ocr_confidence = ocr.confidence
        document.quality = ocr.quality
        document.text_content = ocr.text
        document.page_count = max(ocr.page_count, 1)
        document.extraction_mode = ocr.mode
        document.processing_message = ocr.message

        if ocr.quality == "unreadable":
            document.status = "failed"
            if actor:
                log_event(
                    db, claim, "document_unreadable",
                    f"{document.original_filename} could not be read clearly.",
                    actor=actor, message_key="activity.document_unreadable",
                    metadata={"document_id": document.id, "reason": ocr.message},
                )
            else:
                log_event(
                    db, claim, "document_unreadable",
                    f"{document.original_filename} could not be read clearly.",
                    actor_type="ai", message_key="activity.document_unreadable",
                    metadata={"document_id": document.id, "reason": ocr.message},
                )
            db.commit()
            self.recalculate(db, claim)
            return document

        doc_type, type_confidence = self.classify_documents(
            ocr.text, document.original_filename, document.doc_type
        )
        if document.doc_type in ("other", None):
            document.doc_type = doc_type

        fields = self.extract_claim_information(db, claim, document, ocr.text, ocr.pages)
        db.flush()

        if document.doc_type == "policy":
            if document.is_synthetic:
                if not claim.policy_clauses:
                    self.index_policy(db, claim, document_id=document.id)
            else:
                index_result = self.index_policy_document(db, claim, document, pages=ocr.pages)
                if not index_result["has_meaningful_content"]:
                    db.execute(delete(ExtractedField).where(ExtractedField.document_id == document.id))
                    document.status = "failed"
                    document.processing_message = index_result["reason"]
                    log_event(
                        db, claim, "document_unreadable",
                        f"{document.original_filename} did not contain readable policy clauses.",
                        actor=actor, actor_type="ai" if actor is None else None,
                        actor_name="Sahaara" if actor is None else None,
                        message_key="activity.document_unreadable",
                        metadata={"document_id": document.id, "reason": index_result["reason"]},
                    )
                    db.commit()
                    db.expire(claim, ["extracted_fields"])
                    self.recalculate(db, claim)
                    return document

        document.status = "processed"

        actor_name = actor.full_name if actor else "Sahaara"
        log_event(
            db, claim, "document_processed",
            f"{document.original_filename} was processed as a {DOC_TYPE_LABELS.get(document.doc_type, 'document')}.",
            actor=actor, actor_type="ai" if actor is None else None,
            actor_name=actor_name if actor is None else None,
            message_key="activity.document_processed",
            metadata={
                "document_id": document.id,
                "doc_type": document.doc_type,
                "classification_confidence": type_confidence,
                "fields": len(fields),
                "mode": ocr.mode,
                "quality": ocr.quality,
            },
        )
        if fields:
            log_event(
                db, claim, "fields_extracted",
                f"{len(fields)} details were read from {document.original_filename}.",
                actor_type="ai", message_key="activity.fields_extracted",
                metadata={"document_id": document.id, "field_names": [f.field_name for f in fields]},
            )
        db.commit()
        return document

    # -- analysis ----------------------------------------------------------
    def identify_missing_documents(self, readiness: dict) -> list[dict]:
        return readiness["missing_documents"]

    def detect_inconsistencies(self, readiness: dict) -> list[dict]:
        return readiness["conflicts"]

    def retrieve_policy_clauses(self, db: Session, claim: Claim, question: str) -> list[dict]:
        return retrieval.retrieve_policy_clauses(db, claim, question)

    def rerank_policy_results(self, question: str, candidates: list[dict]) -> tuple[list[dict], str]:
        return retrieval.rerank_policy_results(question, candidates)

    def generate_simple_explanation(
        self, question: str, clauses: list[dict], language: str, has_policy: bool = True
    ) -> dict:
        return llm.generate_policy_answer(question, clauses, language, has_policy)

    def answer_policy_question(
        self, db: Session, claim: Claim, user: User, question: str, language: str
    ) -> dict:
        has_policy = any(d.doc_type == "policy" and d.status == "processed" for d in claim.documents)
        candidates = self.retrieve_policy_clauses(db, claim, question) if has_policy else []
        reranked, rerank_method = self.rerank_policy_results(question, candidates)
        effective_clauses = list(reranked)
        if candidates and reranked:
            strong_candidates = [
                c for c in candidates if c.get("base_score", c.get("score", 0.0)) >= 2.0
            ]
            conflict_pairs = llm._detect_conflict_pairs(strong_candidates)
            reranked_ids = {c["id"] for c in reranked if c.get("id")}
            extra_ids = {
                c["id"]
                for a, b in conflict_pairs
                if (a.get("id") in reranked_ids or b.get("id") in reranked_ids)
                for c in (a, b)
                if c.get("id") and c["id"] not in reranked_ids
            }
            for c in strong_candidates:
                if c.get("id") in extra_ids:
                    effective_clauses.append(c)

        result = self.generate_simple_explanation(question, effective_clauses, language, has_policy)
        grounded = bool(result["grounded"]) and not result.get("refused_guarantee")
        cited_ids = result.get("cited_clause_ids")
        if isinstance(cited_ids, list):
            id_set = set(cited_ids)
            cited_clauses = [c for c in effective_clauses if c["id"] in id_set]
        elif result.get("provider") == "demo_template":
            cited_clauses = reranked[:1]
        else:
            cited_clauses = []
        citations = retrieval.build_citations(cited_clauses) if grounded else []
        confidence = retrieval.confidence_from(cited_clauses) if grounded and cited_clauses else 0.0

        exchange = AssistantExchange(
            claim_id=claim.id,
            user_id=user.id,
            question=question[:2000],
            answer=result["answer"],
            language=language,
            citations=citations,
            grounded=grounded,
            provider=result["provider"],
        )
        db.add(exchange)
        log_event(
            db, claim, "policy_question",
            f"Policy question asked: \u201c{question[:140]}\u201d",
            actor=user, message_key="activity.policy_question",
            metadata={
                "grounded": grounded,
                "refused_guarantee": bool(result.get("refused_guarantee")),
                "citations": [c["section"] for c in citations],
            },
        )
        db.commit()

        return {
            "id": exchange.id,
            "question": question,
            "answer": result["answer"],
            "language": language,
            "grounded": grounded,
            "refused_guarantee": bool(result.get("refused_guarantee")),
            "citations": citations,
            "confidence": confidence,
            "retrieval": {
                "candidates": len(candidates),
                "rerank_method": rerank_method,
                "semantic": any(c.get("retrieval_method") == "hybrid_sie" for c in candidates),
            },
            "provider": result["provider"],
            "created_at": exchange.created_at.isoformat(),
        }

    def calculate_claim_readiness(self, db: Session, claim: Claim) -> dict:
        return readiness_service.evaluate_claim(db, claim)

    def recalculate(self, db: Session, claim: Claim) -> dict:
        """Sync claim fields, stage and status from documents and findings."""
        self._sync_claim_fields(db, claim)
        readiness = self.calculate_claim_readiness(db, claim)
        claim.stage = readiness["stage"]
        if readiness["has_pack"]:
            claim.status = "pack_generated"
        elif readiness["score"] >= 90 and not any(
            issue["severity"] == "blocking" for issue in readiness["issues"]
        ):
            claim.status = "ready_for_review"
        elif claim.documents or claim.discharge_date:
            claim.status = "in_progress"
        else:
            claim.status = "draft"
        db.commit()
        return readiness

    def _sync_claim_fields(self, db: Session, claim: Claim) -> None:
        for field_name, attr in CLAIM_FIELD_ATTRS.items():
            rows = [
                row
                for row in claim.fields
                if row.field_name == field_name and row.status != "rejected"
            ]
            if not rows:
                continue
            confirmed = [r for r in rows if r.status == "confirmed"]
            pool = confirmed or rows
            best = max(pool, key=lambda r: (r.status == "confirmed", r.confidence))
            value: object = best.value
            if field_name in {"admission_date", "discharge_date"}:
                try:
                    value = date.fromisoformat(best.value)
                except ValueError:
                    continue
            elif field_name == "bill_amount":
                try:
                    value = float(best.value)
                except ValueError:
                    continue
            setattr(claim, attr, value)
        if claim.treatment_summary is None:
            discharge = next(
                (d for d in claim.documents if d.doc_type == "discharge_summary" and d.text_content),
                None,
            )
            if discharge and discharge.text_content:
                claim.treatment_summary = discharge.text_content.strip()[:400]
        if claim.admission_date and claim.discharge_date:
            if claim.discharge_date < claim.admission_date:
                pass  # surfaced as a conflict by readiness checks
        db.commit()

    # -- policy indexing ---------------------------------------------------
    def index_policy(
        self, db: Session, claim: Claim, *, document_id: str | None = None
    ) -> dict:
        if not claim.policy_clauses:
            for clause in POLICY_CLAUSES:
                db.add(
                    PolicyClause(
                        claim_id=claim.id,
                        document_id=document_id,
                        section=clause["section"],
                        heading=clause["heading"],
                        text=clause["text"],
                        page=clause["page"],
                        clause_type="general",
                        source="seed_template",
                        keywords=clause["keywords"],
                        simple_explanation=clause["simple"],
                    )
                )
            db.commit()
        return retrieval.index_policy_clauses(db, claim)

    def index_policy_document(
        self,
        db: Session,
        claim: Claim,
        document: Document,
        *,
        pages: list[str] | None = None,
    ) -> dict:
        """Parse and index an uploaded policy PDF, scoped to document.id."""
        ocr_pages = pages if pages is not None else ([document.text_content] if document.text_content else [])
        parsed = parse_policy_pages(ocr_pages, fallback_text=document.text_content or "")
        if not parsed.has_meaningful_content:
            return {
                "clauses": 0,
                "has_meaningful_content": False,
                "reason": parsed.reason,
                "semantic_index": False,
                "mode": "unindexed",
            }

        existing_rows = list(
            db.scalars(
                select(PolicyClause).where(
                    PolicyClause.claim_id == claim.id,
                    PolicyClause.document_id == document.id,
                )
            )
        )
        existing_by_key = {(row.section, row.heading, row.page): row for row in existing_rows}
        matched_ids: set[str] = set()

        for item in parsed.clauses:
            key = (item.section, item.heading, item.page)
            existing = existing_by_key.get(key)
            if existing is not None:
                matched_ids.add(existing.id)
                if existing.text != item.text:
                    existing.text = item.text
                    existing.embedding = None  # Invalidate stale embedding on text change
                existing.clause_type = item.clause_type
                existing.keywords = item.keywords
                existing.source = "parsed_pdf"
            else:
                db.add(
                    PolicyClause(
                        claim_id=claim.id,
                        document_id=document.id,
                        section=item.section,
                        heading=item.heading,
                        text=item.text,
                        page=item.page,
                        clause_type=item.clause_type,
                        source="parsed_pdf",
                        keywords=item.keywords,
                        simple_explanation={},
                    )
                )

        for stale in existing_rows:
            if stale.id not in matched_ids:
                db.delete(stale)

        db.flush()
        db.expire(claim, ["policy_clauses"])
        try:
            index_meta = retrieval.index_policy_clauses(db, claim)
        except Exception:
            db.rollback()
            db.execute(
                delete(PolicyClause).where(
                    PolicyClause.claim_id == claim.id,
                    PolicyClause.document_id == document.id,
                )
            )
            db.commit()
            db.expire(claim, ["policy_clauses"])
            raise
        db.commit()
        return {"has_meaningful_content": True, "reason": None, **index_meta}

    # -- claim pack --------------------------------------------------------
    def create_claim_pack(
        self, db: Session, claim: Claim, user: User, confirmed: bool = True
    ) -> ClaimPackVersion:
        if not confirmed:
            raise ValueError("Claim pack generation must be confirmed before it starts.")
        readiness = self.recalculate(db, claim)
        version = (max([p.version for p in claim.packs], default=0)) + 1
        filename = f"{claim.reference}-v{version}.pdf"
        temp_output = settings.STORAGE_DIR / "packs" / filename

        citations = [
            {
                "section": clause.section,
                "heading": clause.heading,
                "page": clause.page,
                "quote": clause.text,
            }
            for clause in claim.policy_clauses
            if clause.section in {"3.1", "4.1", "5.1", "6.1", "7.3", "9.1"}
        ]
        build_claim_pack_pdf(
            claim=claim,
            readiness=readiness,
            output_path=Path(temp_output),
            version=version,
            generated_by=user.full_name,
            citations=citations,
        )
        from app.services.storage import blob_enabled, save_bytes

        stored_pack_path = str(temp_output)
        if blob_enabled():
            stored_pack_path = save_bytes(
                "packs",
                Path(temp_output).read_bytes(),
                ".pdf",
                content_type="application/pdf",
                filename=filename,
            )

        pack = ClaimPackVersion(
            claim_id=claim.id,
            version=version,
            status="draft",
            file_path=stored_pack_path,
            readiness_score=float(readiness["score"]),
            readiness_breakdown={"checks": readiness["checks"]},
            summary={
                "missing_documents": [m["label"]["en"] for m in readiness["missing_documents"]],
                "conflicts": [c["field"] for c in readiness["conflicts"]],
                "documents": len(claim.documents),
                "citations": len(citations),
                "disclaimer": "DRAFT — FOR HUMAN REVIEW — NOT SUBMITTED TO INSURER",
            },
            generated_by_id=user.id,
        )
        db.add(pack)
        claim.status = "pack_generated"
        claim.stage = 5
        log_event(
            db, claim, "claim_pack_generated",
            f"Claim preparation report version {version} generated for human review.",
            actor=user, message_key="activity.claim_pack_generated",
            metadata={"version": version, "readiness_score": readiness["score"]},
        )
        db.commit()
        db.refresh(pack)
        return pack

    # -- view helpers ------------------------------------------------------
    def claim_overview(self, db: Session, claim: Claim) -> dict:
        readiness = self.calculate_claim_readiness(db, claim)
        next_action = derive_next_action(db, claim, readiness)
        return {"readiness": readiness, "next_action": next_action}


orchestrator = SahaaraOrchestrator()
