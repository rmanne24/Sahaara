"""Answer generation.

A configured LLM writes the explanation; otherwise a deterministic grounded
template is used. In both paths the answer is built only from retrieved clauses,
citations are attached, and questions asking for a guarantee of approval are
refused in every language.
"""
from __future__ import annotations

import logging
import re

import httpx

from app.core.config import settings
from app.services.sie import sie_client

logger = logging.getLogger("sahaara.llm")

GUARANTEE_PATTERNS = (
    r"guarantee",
    r"guaranteed",
    r"sure(?:ly)? (?:will|to) (?:be )?(?:approved|paid|reimbursed)",
    r"will (?:my |the )?claim (?:definitely|surely|certainly)",
    r"100\s?%",
    r"approve (?:my|the) claim",
    r"confirm (?:that )?(?:my|the) claim (?:is|will be) approved",
    r"గ్యారంటీ",
    r"तय हो|गारंटी|पक्का",
)

APPROVAL_ASSURANCE_EN = (
    "I cannot promise that a claim will be approved — only the insurer decides that after "
    "reviewing your documents. What I can do is help you prepare a complete, well-organised "
    "claim so nothing is missing. Sahaara never submits a claim on its own; a human reviewer "
    "checks it first."
)
APPROVAL_ASSURANCE_TE = (
    "క్లెయిమ్ ఆమోదం పొందుతుందని నేను హామీ ఇవ్వలేను — పత్రాలను పరిశీలించిన తర్వాత నిర్ణయం ఇన్సూరెర్‌దే. "
    "నేను చేయగలిగినది, ఏమీ మిస్ కాకుండా పూర్తిగా క్లెయిమ్ సిద్ధం చేయడంలో సహాయం చేయడం. "
    "సహారా ఏ క్లెయిమ్‌ను తనంతట తాను సమర్పించదు."
)
APPROVAL_ASSURANCE_HI = (
    "मैं यह वादा नहीं कर सकती कि दावा स्वीकृत हो जाएगा — दस्तावेज़ जाँचने के बाद निर्णय बीमा कंपनी का होता है। "
    "मैं केवल यह मदद कर सकती हूँ कि आपका दावा पूरा और व्यवस्थित हो, कुछ भी छूटे नहीं। "
    "सहारा कोई दावा स्वयं जमा नहीं करता।"
)

NOT_FOUND = {
    "en": (
        "I could not find an answer to this in the policy document you uploaded. "
        "I will not guess about coverage. Please check your policy wording, or call the "
        "insurer's helpline listed on your policy schedule."
    ),
    "te": (
        "మీరు అప్‌లోడ్ చేసిన పాలసీ పత్రంలో ఈ ప్రశ్నకు సమాధానం నాకు కనిపించలేదు. "
        "కవరేజ్ గురించి నేను ఊహించను. దయచేసి మీ పాలసీ పత్రాన్ని చూడండి లేదా ఇన్సూరెర్ హెల్ప్‌లైన్‌కు కాల్ చేయండి."
    ),
    "hi": (
        "आपकी अपलोड की गई पॉलिसी में इस प्रश्न का उत्तर मुझे नहीं मिला। "
        "कवरेज के बारे में मैं अनुमान नहीं लगाऊँगी। कृपया पॉलिसी शब्दावली देखें या बीमा कंपनी के हेल्पलाइन पर कॉल करें।"
    ),
}

NO_POLICY = {
    "en": "I do not have your policy document yet. Upload your insurance policy and I can explain its clauses with the exact page and section.",
    "te": "మీ పాలసీ పత్రం ఇంకా నా దగ్గర లేదు. మీ ఇన్సూరెన్స్ పాలసీని అప్‌లోడ్ చేయండి, అప్పుడు పేజీ మరియు సెక్షన్‌తో వివరించగలను.",
    "hi": "आपकी पॉलिसी अभी मेरे पास नहीं है। बीमा पॉलिसी अपलोड करें, फिर मैं पेज और सेक्शन के साथ समझा सकती हूँ।",
}

FRAMING = {
    "en": "Here is what your policy says",
    "te": "మీ పాలసీలో ఇలా ఉంది",
    "hi": "आपकी पॉलिसी में यह लिखा है",
}

DISCLAIMER = {
    "en": "This is an explanation of your policy wording, not a decision on your claim. Only the insurer can approve a claim.",
    "te": "ఇది మీ పాలసీ పదాల వివరణ మాత్రమే, క్లెయిమ్‌పై నిర్ణయం కాదు. క్లెయిమ్‌ను ఆమోదించగలిగినది ఇన్సూరెర్ మాత్రమే.",
    "hi": "यह आपकी पॉलिसी की शब्दावली की व्याख्या है, दावे पर निर्णय नहीं। दावा केवल बीमा कंपनी ही स्वीकृत कर सकती है।",
}


def is_guarantee_request(text: str) -> bool:
    lowered = text.lower()
    return any(re.search(pattern, lowered) for pattern in GUARANTEE_PATTERNS)


def refusal(language: str) -> str:
    return {
        "te": APPROVAL_ASSURANCE_TE,
        "hi": APPROVAL_ASSURANCE_HI,
    }.get(language, APPROVAL_ASSURANCE_EN)


def llm_available() -> bool:
    return settings.LLM_PROVIDER != "demo" and bool(settings.OPENAI_API_KEY)


def _chat(messages: list[dict], temperature: float = 0.2, max_tokens: int = 500) -> str | None:
    if not llm_available():
        return None
    try:
        response = httpx.post(
            f"{settings.OPENAI_BASE_URL.rstrip('/')}/chat/completions",
            headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
            json={
                "model": settings.OPENAI_MODEL,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
            },
            timeout=settings.LLM_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"].strip()
    except Exception as exc:  # noqa: BLE001
        logger.warning("LLM call failed: %s", exc)
        return None


LANGUAGE_NAME = {"en": "English", "te": "Telugu", "hi": "Hindi"}


def _template_answer(question: str, clauses: list[dict], language: str) -> str:
    top = clauses[0]
    simple = (top.get("simple") or {}).get(language) or (top.get("simple") or {}).get("en", "")
    quote = top["text"]
    lines = [
        f"{FRAMING.get(language, FRAMING['en'])} (Section {top['section']}, page {top['page']}):",
        f"\"{quote}\"",
    ]
    if simple:
        lines.append("")
        lines.append(simple)
    lines.append("")
    lines.append(DISCLAIMER.get(language, DISCLAIMER["en"]))
    return "\n".join(lines)


def build_policy_prompt(question: str, clauses: list[dict], language: str) -> str:
    blocks: list[str] = []
    for c in clauses:
        doc_name = c.get("document_name") or "Uploaded policy"
        doc_id = c.get("document_id") or "legacy"
        clause_type = c.get("clause_type") or "general"
        blocks.append(
            f"[Document: {doc_name} | document_id: {doc_id} | clause_type: {clause_type} | "
            f"Section {c['section']}, page {c['page']}] {c['heading']}: {c['text']}"
        )
    context = "\n\n".join(blocks)
    return (
        "You explain an Indian health-insurance policy to a senior citizen in simple language, "
        f"in {LANGUAGE_NAME.get(language, 'English')}. Use ONLY the clauses provided. "
        "Never promise that a claim will be approved. Never add coverage that is not in the text. "
        "Different uploaded documents may represent different policy versions, riders, addenda, "
        "or other documents. Do not assume that the newest document is authoritative, and do not "
        "silently merge conflicting clauses. If documents conflict and their relationship cannot "
        "be established from the text, explain the ambiguity with each document name and ask the "
        "user to verify the applicable policy wording. "
        "Answer in at most five short sentences, mention the section number, then add one line "
        "reminding the reader that only the insurer decides claims. Ask the user to confirm "
        "anything unclear with the insurer.\n\n"
        f"Policy clauses:\n{context}\n\nQuestion: {question}\nAnswer:"
    )


def generate_policy_answer(
    question: str, clauses: list[dict], language: str, has_policy: bool = True
) -> dict:
    language = language if language in {"en", "te", "hi"} else "en"
    if is_guarantee_request(question):
        return {
            "answer": refusal(language),
            "grounded": True,
            "refused_guarantee": True,
            "provider": "guardrail",
        }
    if not has_policy:
        return {
            "answer": NO_POLICY.get(language, NO_POLICY["en"]),
            "grounded": False,
            "refused_guarantee": False,
            "provider": "demo",
        }
    if not clauses:
        return {
            "answer": NOT_FOUND.get(language, NOT_FOUND["en"]),
            "grounded": False,
            "refused_guarantee": False,
            "provider": "demo",
        }

    prompt = build_policy_prompt(question, clauses, language)
    answer = _chat(
        [
            {"role": "system", "content": "You are Sahaara, a careful, warm claims companion."},
            {"role": "user", "content": prompt},
        ]
    )
    if answer:
        return {
            "answer": answer,
            "grounded": True,
            "refused_guarantee": False,
            "provider": "openai",
        }
    return {
        "answer": _template_answer(question, clauses, language),
        "grounded": True,
        "refused_guarantee": False,
        "provider": "demo_template",
    }


def explain_next_action(next_action: dict, language: str) -> str:
    """Optional LLM rewording of the deterministic next action."""
    if not llm_available():
        return next_action["message"].get(language) or next_action["message"]["en"]
    prompt = (
        f"Rewrite this guidance for a senior citizen in {LANGUAGE_NAME.get(language, 'English')} "
        "in one warm sentence. Do not add new facts or promises.\n\n"
        f"{next_action['message'].get('en')}"
    )
    answer = _chat([{"role": "user", "content": prompt}], max_tokens=120)
    return answer or next_action["message"].get(language) or next_action["message"]["en"]


def service_status() -> dict:
    return {
        "provider": settings.OPENAI_MODEL if llm_available() else "demo_template",
        "mode": "live" if llm_available() else "demo",
        "configured": llm_available(),
        "missing": [] if llm_available() else ["OPENAI_API_KEY"],
        "sie": sie_client.status(),
    }
