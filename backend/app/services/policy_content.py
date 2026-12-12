"""Synthetic policy knowledge base for the demo claim.

The wording is fictional and belongs to "Nirvaha General Insurance" — no real
insurer, scheme or policy number is referenced. Each clause carries plain-language
explanations in English, Telugu and Hindi so answers stay grounded in the source
clause while still being understandable.
"""
from __future__ import annotations

POLICY_META = {
    "insurer": "Nirvaha General Insurance Co. Ltd.",
    "product": "Arogya Suraksha Family Health Policy",
    "policy_number": "NSP/2024/KA/8891347",
    "sum_insured": 500000.0,
    "policy_period": "01 April 2026 to 31 March 2027",
    "insured_name": "Lakshmi Devi",
    "page_count": 12,
}

POLICY_CLAUSES: list[dict] = [
    {
        "section": "3.1",
        "heading": "Room rent, boarding and nursing expenses",
        "page": 4,
        "text": (
            "Room rent charges are payable up to 1% of the Sum Insured per day. "
            "For a Sum Insured of Rs. 5,00,000 the eligible room rent is Rs. 5,000 per day. "
            "Where the room tariff exceeds this limit, the hospitalisation expenses shall be "
            "reduced proportionately, including associated medical practitioner fees."
        ),
        "keywords": "room rent boarding nursing limit 1% per day proportionate deduction",
        "simple": {
            "en": (
                "Your policy pays for a hospital room up to ₹5,000 per day. "
                "If the room costs more, the bill is reduced in the same proportion, "
                "not just the room charge."
            ),
            "te": (
                "మీ పాలసీ రోజుకు ₹5,000 వరకు గది ఖర్చును చెల్లిస్తుంది. "
                "గది ఖర్చు ఎక్కువైతే, మొత్తం బిల్లు ఆ నిష్పత్తిలో తగ్గించబడుతుంది."
            ),
            "hi": (
                "आपकी पॉलिसी प्रतिदिन ₹5,000 तक कमरे का खर्च देती है। "
                "कमरा इससे महंगा होने पर पूरा बिल उसी अनुपात में कम किया जाता है।"
            ),
        },
    },
    {
        "section": "3.2",
        "heading": "Intensive Care Unit (ICU) charges",
        "page": 4,
        "text": (
            "ICU charges are payable up to 2% of the Sum Insured per day, "
            "that is Rs. 10,000 per day for a Sum Insured of Rs. 5,00,000. "
            "ICU charges are not subject to the room rent proportion deduction."
        ),
        "keywords": "icu intensive care 2% per day limit",
        "simple": {
            "en": "ICU care is covered up to ₹10,000 per day.",
            "te": "ఐసీయూ ఖర్చు రోజుకు ₹10,000 వరకు కవర్ చేయబడుతుంది.",
            "hi": "आईसीयू खर्च प्रतिदिन ₹10,000 तक कवर होता है।",
        },
    },
    {
        "section": "4.1",
        "heading": "Pre-hospitalisation and post-hospitalisation expenses",
        "page": 5,
        "text": (
            "Medical expenses incurred 60 days before admission and 90 days after "
            "discharge for the same illness are payable, provided they are supported "
            "by original bills and a doctor's advice."
        ),
        "keywords": "pre hospitalisation post 60 days 90 days expenses",
        "simple": {
            "en": "Bills from 60 days before and 90 days after the hospital stay can be included.",
            "te": "ఆసుపత్రిలో చేరకముందు 60 రోజుల మరియు డిశ్చార్జ్ తర్వాత 90 రోజుల బిల్లులు చేర్చవచ్చు.",
            "hi": "भर्ती से 60 दिन पहले और छुट्टी के 90 दिन बाद तक के बिल जोड़े जा सकते हैं।",
        },
    },
    {
        "section": "5.1",
        "heading": "Waiting periods",
        "page": 6,
        "text": (
            "An initial waiting period of 30 days applies to all illnesses. "
            "A waiting period of 24 months applies to pre-existing diseases, and "
            "12 months applies to listed ailments including cataract, hernia and joint replacement. "
            "Accidental injury is covered from the first day of the policy."
        ),
        "keywords": "waiting period 30 days 24 months pre-existing 12 months cataract hernia accident",
        "simple": {
            "en": (
                "Illnesses are covered after 30 days. Pre-existing conditions need 24 months, "
                "and cataract, hernia or joint replacement need 12 months. Accidents are covered from day one."
            ),
            "te": (
                "అనారోగ్యాలు 30 రోజుల తర్వాత కవర్ అవుతాయి. ముందే ఉన్న వ్యాధులకు 24 నెలలు, "
                "కంటిశుక్లం/హెర్నియాకు 12 నెలలు. ప్రమాదాలు మొదటి రోజు నుండే కవర్."
            ),
            "hi": (
                "बीमारियाँ 30 दिन बाद कवर होती हैं। पहले से मौजूद बीमारी के लिए 24 महीने, "
                "मोतियाबिंद/हर्निया के लिए 12 महीने। दुर्घटना पहले दिन से कवर है।"
            ),
        },
    },
    {
        "section": "6.1",
        "heading": "Documents required for reimbursement claims",
        "page": 7,
        "text": (
            "A reimbursement claim must be supported by: the completed claim form, "
            "the discharge summary, all original hospital bills and payment receipts, "
            "prescriptions and investigation reports, the policy copy, and bank details "
            "with a cancelled cheque. Claims with unreadable bills will be returned for "
            "clarification and may delay settlement."
        ),
        "keywords": "documents required claim form discharge summary original bills prescriptions investigation reports policy copy cancelled cheque",
        "simple": {
            "en": (
                "You must send the claim form, discharge summary, original bills, prescriptions, "
                "test reports, the policy copy, and bank details with a cancelled cheque."
            ),
            "te": (
                "క్లెయిమ్ ఫారం, డిశ్చార్జ్ సమ్మరీ, అసలు బిల్లులు, ప్రిస్క్రిప్షన్లు, పరీక్ష నివేదికలు, "
                "పాలసీ కాపీ, రద్దు చేసిన చెక్‌తో బ్యాంకు వివరాలు పంపాలి."
            ),
            "hi": (
                "क्लेम फॉर्म, डिस्चार्ज सारांश, मूल बिल, पर्चे, जाँच रिपोर्ट, पॉलिसी कॉपी और "
                "रद्द चेक के साथ बैंक विवरण भेजना ज़रूरी है।"
            ),
        },
    },
    {
        "section": "7.3",
        "heading": "Time limit for submission",
        "page": 8,
        "text": (
            "Reimbursement claims must be submitted within 30 days of the date of discharge. "
            "Claims submitted later may be considered only where a written reason for the "
            "delay is provided and accepted by the insurer."
        ),
        "keywords": "30 days discharge submission time limit delay",
        "simple": {
            "en": "Send the claim within 30 days of leaving hospital.",
            "te": "ఆసుపత్రి నుండి డిశ్చార్జ్ అయిన 30 రోజుల్లో క్లెయిమ్ పంపాలి.",
            "hi": "अस्पताल से छुट्टी के 30 दिन के भीतर क्लेम भेजें।",
        },
    },
    {
        "section": "8.2",
        "heading": "Exclusions",
        "page": 8,
        "text": (
            "Expenses for cosmetic surgery, dental treatment not requiring hospitalisation, "
            "self-inflicted injury, vitamins and nutritional supplements, and treatment taken "
            "outside India are excluded from this policy."
        ),
        "keywords": "exclusions cosmetic dental self inflicted vitamins nutritional supplements outside india",
        "simple": {
            "en": "Cosmetic surgery, dental care, supplements and treatment outside India are not covered.",
            "te": "అందమైన శస్త్రచికిత్సలు, దంత చికిత్స, సప్లిమెంట్లు, భారతదేశం వెలుపలి చికిత్స కవర్ కాదు.",
            "hi": "कॉस्मेटिक सर्जरी, दंत चिकित्सा, सप्लीमेंट और भारत के बाहर इलाज कवर नहीं है।",
        },
    },
    {
        "section": "9.1",
        "heading": "Co-payment",
        "page": 9,
        "text": (
            "A co-payment of 10% is applicable to each claim where the insured person is "
            "above 60 years of age at the time of admission. The co-payment is deducted "
            "from the admissible claim amount after the room rent proportion calculation."
        ),
        "keywords": "co-payment copay 10% 60 years age deduction",
        "simple": {
            "en": "If you are above 60, you pay 10% of the approved amount yourself.",
            "te": "60 ఏళ్లు పైబడిన వారు ఆమోదించిన మొత్తంలో 10% తామే చెల్లించాలి.",
            "hi": "60 वर्ष से अधिक होने पर स्वीकृत राशि का 10% आपको देना होता है।",
        },
    },
    {
        "section": "10.4",
        "heading": "Ayurveda, Yoga, Unani, Siddha and Homeopathy (AYUSH)",
        "page": 9,
        "text": (
            "AYUSH treatment taken in a government hospital or in an AYUSH hospital with "
            "at least 30 in-patient beds is payable up to the Sum Insured, subject to a "
            "co-payment of 10% and a maximum of Rs. 1,00,000 per policy year."
        ),
        "keywords": "ayush ayurveda homeopathy siddha unani 30 beds limit",
        "simple": {
            "en": "AYUSH treatment is covered up to ₹1,00,000 per year in an eligible hospital.",
            "te": "అర్హత ఉన్న ఆసుపత్రిలో ఆయుష్ చికిత్స సంవత్సరానికి ₹1,00,000 వరకు కవర్.",
            "hi": "योग्य अस्पताल में आयुष इलाज सालाना ₹1,00,000 तक कवर है।",
        },
    },
    {
        "section": "11.2",
        "heading": "Cashless facility and network hospitals",
        "page": 10,
        "text": (
            "Cashless treatment is available only at network hospitals listed on the insurer's "
            "website. At a non-network hospital the insured must pay the hospital and then "
            "apply for reimbursement under Clause 6.1. Pre-authorisation is required for all "
            "planned admissions at network hospitals."
        ),
        "keywords": "cashless network hospital reimbursement pre-authorisation planned admission",
        "simple": {
            "en": (
                "Cashless works only at network hospitals. At other hospitals you pay first and "
                "then claim reimbursement."
            ),
            "te": "నెట్‌వర్క్ ఆసుపత్రుల్లో మాత్రమే క్యాష్‌లెస్. ఇతర ఆసుపత్రుల్లో ముందు చెల్లించి తర్వాత రీయింబర్స్‌మెంట్ క్లెయిమ్ చేయాలి.",
            "hi": "कैशलेस केवल नेटवर्क अस्पतालों में। अन्य अस्पताल में पहले भुगतान करें, फिर प्रतिपूर्ति का दावा करें।",
        },
    },
]

# Questions whose answers are deliberately outside this policy, used to prove the
# assistant admits when information is unavailable.
UNSUPPORTED_TOPICS = (
    "maternity",
    "pregnancy",
    "newborn",
    "dental implant",
    "cosmetic",
    "international",
    "overseas",
)

UNSUPPORTED_TOPIC_SYNONYMS: dict[str, tuple[str, ...]] = {
    "maternity": ("maternity", "pregnancy", "childbirth", "obstetric", "delivery"),
    "pregnancy": ("pregnancy", "maternity", "childbirth", "obstetric", "prenatal"),
    "newborn": ("newborn", "neonatal", "infant"),
    "dental implant": ("dental implant", "dental", "orthodontic", "prosthodontic"),
    "cosmetic": ("cosmetic", "aesthetic", "plastic surgery"),
    "international": ("international", "overseas", "abroad", "foreign"),
    "overseas": ("overseas", "international", "abroad", "foreign"),
}
