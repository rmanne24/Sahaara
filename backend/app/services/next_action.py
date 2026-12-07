"""Derive the single most important next action for the senior home screen."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import Claim


def derive_next_action(db: Session, claim: Claim, readiness: dict) -> dict:
    if not claim.documents and not claim.discharge_date:
        return {
            "code": "tell_us_about_visit",
            "title": {
                "en": "Let's start with your hospital visit",
                "te": "మీ ఆసుపత్రి సందర్శనతో ప్రారంభిద్దాం",
                "hi": "अपने अस्पताल में भर्ती होने से शुरू करें",
            },
            "message": {
                "en": "Tell me the hospital name and your dates. You can speak — no typing needed.",
                "te": "ఆసుపత్రి పేరు మరియు తేదీలు చెప్పండి. మాట్లాడితే సరిపోతుంది — టైప్ అవసరం లేదు.",
                "hi": "अस्पताल का नाम और तारीखें बताइए। बोलिए — टाइप करने की ज़रूरत नहीं।",
            },
            "action_label": {
                "en": "Tell us about your visit",
                "te": "మీ సందర్శన గురించి చెప్పండి",
                "hi": "अपने भर्ती होने के बारे में बताएं",
            },
            "route": "/app/claim/create",
            "severity": "info",
            "icon": "hospital",
        }

    blocking = [i for i in readiness["issues"] if i["severity"] == "blocking"]
    if blocking:
        issue = blocking[0]
        return {
            "code": issue["code"],
            "title": issue["title"],
            "message": issue["message"],
            "action_label": issue["action_label"],
            "route": issue["route"],
            "severity": "blocking",
            "icon": "upload" if "upload" in issue["action_label"]["en"].lower() else "alert",
            "document_id": issue.get("document_id"),
        }

    attention = [i for i in readiness["issues"] if i["severity"] == "attention"]
    if attention:
        issue = attention[0]
        return {
            "code": issue["code"],
            "title": issue["title"],
            "message": issue["message"],
            "action_label": issue["action_label"],
            "route": issue["route"],
            "severity": "attention",
            "icon": "check",
            "document_id": issue.get("document_id"),
        }

    if not readiness["caregiver"]["active"] and readiness["caregiver"]["pending"] == 0:
        return {
            "code": "invite_caregiver",
            "title": {
                "en": "Would you like your family to help?",
                "te": "మీ కుటుంబం సహాయం చేయాలనుకుంటున్నారా?",
                "hi": "क्या आप चाहेंगी कि परिवार मदद करे?",
            },
            "message": {
                "en": "You can invite your daughter to help with documents. You stay in control and can stop her access any time.",
                "te": "పత్రాలలో సహాయం కోసం మీ కూతురిని ఆహ్వానించవచ్చు. నియంత్రణ మీ చేతుల్లోనే ఉంటుంది.",
                "hi": "दस्तावेज़ों में मदद के लिए बेटी को आमंत्रित कर सकती हैं। नियंत्रण आपके पास रहेगा।",
            },
            "action_label": {
                "en": "Invite my daughter",
                "te": "నా కూతురిని ఆహ్వానించండి",
                "hi": "बेटी को आमंत्रित करें",
            },
            "route": "/app/family",
            "severity": "info",
            "icon": "family",
        }

    if not readiness["has_pack"]:
        return {
            "code": "generate_claim_pack",
            "title": {
                "en": "Everything looks complete",
                "te": "అన్నీ పూర్తయ్యాయి",
                "hi": "सब कुछ पूरा लगता है",
            },
            "message": {
                "en": "All required documents are readable and the details agree. You can prepare your claim pack for a human to review.",
                "te": "అవసరమైన పత్రాలన్నీ స్పష్టంగా ఉన్నాయి, వివరాలు సరిపోతున్నాయి. మానవ సమీక్ష కోసం క్లెయిమ్ ప్యాక్ సిద్ధం చేయవచ్చు.",
                "hi": "सभी ज़रूरी दस्तावेज़ साफ़ हैं और विवरण मेल खाते हैं। मानव समीक्षा के लिए क्लेम पैक तैयार कर सकती हैं।",
            },
            "action_label": {
                "en": "Generate claim preparation report",
                "te": "క్లెయిమ్ తయారీ నివేదికను రూపొందించండి",
                "hi": "क्लेम तैयारी रिपोर्ट बनाएं",
            },
            "route": "/app/claim-pack",
            "severity": "success",
            "icon": "document",
        }

    return {
        "code": "all_done",
        "title": {
            "en": "Your claim pack is ready to download",
            "te": "మీ క్లెయిమ్ ప్యాక్ డౌన్‌లోడ్‌కు సిద్ధంగా ఉంది",
            "hi": "आपका क्लेम पैक डाउनलोड के लिए तैयार है",
        },
        "message": {
            "en": "Review it once more, then print it and send it to your insurer. Remember: only the insurer can approve a claim.",
            "te": "మరోసారి చూసి, ప్రింట్ చేసి మీ ఇన్సూరెర్‌కు పంపండి. గుర్తుంచుకోండి: క్లెయిమ్ ఆమోదించగలిగినది ఇన్సూరెర్ మాత్రమే.",
            "hi": "एक बार फिर देखें, प्रिंट करें और बीमा कंपनी को भेजें। याद रखें: दावा केवल बीमा कंपनी ही स्वीकृत कर सकती है।",
        },
        "action_label": {
            "en": "Open my claim pack",
            "te": "నా క్లెయిమ్ ప్యాక్ తెరవండి",
            "hi": "मेरा क्लेम पैक खोलें",
        },
        "route": "/app/claim-pack",
        "severity": "success",
        "icon": "document",
    }
