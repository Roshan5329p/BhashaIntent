"""Generate synthetic multilingual code-mixed training and sample datasets.

Creates:
- data/train_text.jsonl (>= 35 utterances per intent per language pair; 810 total)
- data/sample.jsonl (10 clean demo examples across hi-en and te-en)
"""

from __future__ import annotations

import json
from pathlib import Path
import random
import sys
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from src.schemas import DatasetRecord, StatusEnum

REFERENCE_DATE = "2026-12-23"

_SERVICES_HI = [
    ("electricity", "electricity", "bijli", "बिजली"),
    ("water", "water", "paani", "पानी"),
    ("property_tax", "property tax", "house tax", "प्रॉपर्टी टैक्स"),
    ("gas", "gas", "piped gas", "गैस"),
]

_SERVICES_TE = [
    ("electricity", "electricity", "current", "కరెంట్"),
    ("water", "water", "neellu", "నీళ్ళు"),
    ("property_tax", "property tax", "inti pannu", "ఇంటి పన్ను"),
    ("gas", "gas", "gas", "గ్యాస్"),
]

_CONSUMER_IDS = [
    ("004521", "004521"),
    ("000819", "zero zero zero eight one nine"),
    ("007312", "double zero seven three one two"),
    ("019284", "019284"),
    ("003410", "zero zero three four one zero"),
    ("005599", "005599"),
]

_APP_IDS = ["APP-0042", "APP-0198", "004512", "AP2026-09", "APP-7731", "000912"]
_APT_IDS = ["APT-009", "APT-104", "0071", "B204", "APT-332", "0048"]

_LOCATIONS_HI = [
    ("Madhapur", "Madhapur", "माधापुर"),
    ("Sector 14", "Sector 14", "सेक्टर 14"),
    ("Andheri West", "Andheri West", "अंधेरी वेस्ट"),
    ("Indiranagar", "Indiranagar", "इंदिरानगर"),
    ("Powai", "Powai", "पवई"),
    ("Rohini", "Rohini", "रोहिणी"),
]

_LOCATIONS_TE = [
    ("Madhapur", "Madhapur", "మాదాపూర్"),
    ("Banjara Hills", "Banjara Hills", "బంజారా హిల్స్"),
    ("Gachibowli", "Gachibowli", "గచ్చిబౌలి"),
    ("Kukatpally", "Kukatpally", "కూకట్‌పల్లి"),
    ("Ameerpet", "Ameerpet", "అమీర్‌పేట్"),
    ("Begumpet", "Begumpet", "బేగంపేట్"),
]

_DATES_HI = [
    ("2026-12-24", "tomorrow", "कल"),
    ("2026-12-25", "day after tomorrow", "परसों"),
    ("2026-12-28", "next Monday", "अगले सोमवार"),
    ("2026-12-29", "next Tuesday", "अगले मंगलवार"),
    ("2026-12-30", "Wednesday", "बुधवार"),
    ("2027-01-02", "Saturday", "शनिवार"),
]

_DATES_TE = [
    ("2026-12-24", "repu", "రేపు"),
    ("2026-12-25", "ellundi", "ఎల్లుండి"),
    ("2026-12-28", "next Monday", "వచ్చే సోమవారం"),
    ("2026-12-29", "next Tuesday", "వచ్చే మంగళవారం"),
    ("2026-12-30", "Wednesday", "బుధవారం"),
    ("2027-01-02", "Saturday", "శనివారం"),
]

_COMPLAINTS_HI = [
    ("power_outage", "bijli nahi aa rahi", "bijli nahi aa rahi hai", "बिजली नहीं आ रही है"),
    ("power_outage", "light nahi hai subah se", "power cut hai", "सुबह से लाइट नहीं है"),
    ("water_supply", "paani nahi aa raha", "water supply band hai", "पानी नहीं आ रहा है"),
    ("streetlight", "gali ki streetlight nahi chal rahi", "street light kharab hai", "गली की स्ट्रीट लाइट नहीं चल रही"),
    ("garbage", "kachra nahi utha do din se", "garbage collect nahi hua", "दो दिन से कचरा नहीं उठा"),
    ("billing", "wrong bill aaya hai is mahine", "bill zyada aaya hai", "इस महीने गलत बिल आया है"),
    ("other", "naali jam ho gayi hai", "drainage overflow ho raha hai", "नाली जाम हो गई है"),
]

_COMPLAINTS_TE = [
    ("power_outage", "current ravatledu", "power ledu morning nundi", "ఉదయం నుండి కరెంట్ రావట్లేదు"),
    ("power_outage", "current poindi", "no power in our street", "మా వీధిలో కరెంట్ లేదు"),
    ("water_supply", "neellu ravatledu", "water supply ledu", "నీళ్ళు రావట్లేదు"),
    ("streetlight", "street light panicheyatledu", "veedhi light velagatledu", "వీధి లైట్ పనిచేయట్లేదు"),
    ("garbage", "chetha teesukellatledu", "garbage pickup raledu", "చెత్త తీసుకెళ్ళట్లేదు"),
    ("billing", "bill ekkuva vachindi", "wrong bill vachindi", "ఈ నెల తప్పు బిల్ వచ్చింది"),
    ("other", "drainage overflow avutundi", "road meeda neellu nilichayi", "డ్రైనేజీ ఓవర్‌ఫ్లో అవుతోంది"),
]


def _make_record(
    idx: int,
    split: str,
    language_pair: str,
    intent: str,
    transcript: str,
    slots: dict[str, Any],
    expected_status: StatusEnum,
    condition: str,
    negated_actions: list[str] | None = None,
) -> dict[str, Any]:
    rec = DatasetRecord(
        id=f"{split}_{language_pair}_{intent.lower()}_{idx:04d}",
        audio=None,
        speaker_id=None,
        split=split,  # type: ignore[arg-type]
        source="template",
        scenario_id=None,
        language_pair=language_pair,  # type: ignore[arg-type]
        transcript=transcript,
        intent=intent,
        slots=slots,
        expected_status=expected_status,
        negated_actions=negated_actions or [],
        condition=condition,
        reference_date=REFERENCE_DATE,
        consent_public=False,
        native_reviewed=False,
    )
    return rec.model_dump(mode="json")


def _build_hi_en_items() -> dict[str, list[tuple[str, dict[str, Any], StatusEnum, str]]]:
    items: dict[str, list[tuple[str, dict[str, Any], StatusEnum, str]]] = {
        "CHECK_BILL": [],
        "PAY_BILL": [],
        "CHECK_APPLICATION_STATUS": [],
        "REGISTER_COMPLAINT": [],
        "BOOK_APPOINTMENT": [],
        "CANCEL_APPOINTMENT": [],
        "FIND_OFFICE": [],
        "HELP": [],
        "UNKNOWN": [],
    }

    # 1. CHECK_BILL (15 romanized, 15 mixed, 15 native)
    for i in range(15):
        svc, svc_en, svc_ro, svc_hi = _SERVICES_HI[i % len(_SERVICES_HI)]
        cid, cid_spoken = _CONSUMER_IDS[i % len(_CONSUMER_IDS)]
        ro_templates = [
            f"Mera {svc_ro} bill check karo",
            f"Kitna {svc_en} bill aaya hai consumer number {cid}",
            f"{svc_en} bill amount batao please",
            f"Check {svc_en} bill for {cid_spoken}",
            f"Is mahine ka {svc_ro} bill dekhna hai",
        ]
        mix_templates = [
            f"मेरा {svc_en} bill check करो",
            f"{svc_hi} bill amount कितना है",
            f"Consumer number {cid} का {svc_en} bill बताओ",
            f"{svc_en} bill देखना है please check करो",
            f"इस महीने का {svc_en} bill status बताओ",
        ]
        nat_templates = [
            f"मेरा {svc_hi} बिल चेक करो",
            f"{svc_hi} बिल कितना आया है बताओ",
            f"उपभोक्ता संख्या {cid} का {svc_hi} बिल दिखाओ",
            f"मुझे अपना {svc_hi} बिल देखना है",
            f"इस महीने का {svc_hi} बिल बताइए",
        ]
        slots = {"service": svc} if i % 2 == 0 else {"service": svc, "consumer_id": cid}
        items["CHECK_BILL"].append((ro_templates[i % 5], slots, StatusEnum.READY, "romanized"))
        items["CHECK_BILL"].append((mix_templates[i % 5], slots, StatusEnum.READY, "mixed_script"))
        items["CHECK_BILL"].append((nat_templates[i % 5], slots, StatusEnum.READY, "native_script"))

    # 2. PAY_BILL
    for i in range(15):
        svc, svc_en, svc_ro, svc_hi = _SERVICES_HI[i % len(_SERVICES_HI)]
        cid, cid_spoken = _CONSUMER_IDS[i % len(_CONSUMER_IDS)]
        ro_templates = [
            f"Mera {svc_ro} bill pay karna hai consumer id {cid}",
            f"{svc_en} bill payment karo number {cid_spoken}",
            f"Consumer number {cid} ka {svc_en} bill bharna hai",
            f"Pay {svc_en} bill for consumer {cid}",
            f"{svc_ro} bill jama karna hai {cid}",
        ]
        mix_templates = [
            f"मेरा {svc_en} bill pay करना है consumer id {cid}",
            f"{svc_hi} bill payment करो number {cid}",
            f"Consumer number {cid} का {svc_en} bill भरना है",
            f"{svc_en} bill pay करो {cid_spoken}",
            f"मेरा {svc_hi} bill जमा करना है {cid}",
        ]
        nat_templates = [
            f"मेरा {svc_hi} बिल भुगतान करना है संख्या {cid}",
            f"{svc_hi} बिल पे करो नंबर {cid}",
            f"उपभोक्ता नंबर {cid} का {svc_hi} बिल भरना है",
            f"मेरा {svc_hi} बिल जमा कर दो {cid}",
            f"{svc_hi} बिल का भुगतान कीजिए {cid}",
        ]
        slots = {"service": svc, "consumer_id": cid}
        items["PAY_BILL"].append((ro_templates[i % 5], slots, StatusEnum.CONFIRM, "romanized"))
        items["PAY_BILL"].append((mix_templates[i % 5], slots, StatusEnum.CONFIRM, "mixed_script"))
        items["PAY_BILL"].append((nat_templates[i % 5], slots, StatusEnum.CONFIRM, "native_script"))

    # 3. CHECK_APPLICATION_STATUS
    for i in range(15):
        aid = _APP_IDS[i % len(_APP_IDS)]
        ro_templates = [
            f"Meri application {aid} ka status check karo",
            f"Application status batao {aid}",
            f"Track application number {aid}",
            f"Application id {aid} kahan tak pahunchi hai",
            f"Check status of application {aid}",
        ]
        mix_templates = [
            f"मेरी application {aid} का status check करो",
            f"Application status बताओ {aid}",
            f"Track करना है application {aid}",
            f"Application id {aid} का स्टेटस क्या है",
            f"मेरा application {aid} check करो",
        ]
        nat_templates = [
            f"मेरा आवेदन {aid} की स्थिति बताओ",
            f"आवेदन संख्या {aid} का स्टेटस चेक करो",
            f"मेरा अप्लीकेशन {aid} कहाँ तक पहुँचा है",
            f"आवेदन {aid} की जांच करो",
            f"कृपया आवेदन {aid} का स्टेटस बताइए",
        ]
        slots = {"application_id": aid}
        items["CHECK_APPLICATION_STATUS"].append((ro_templates[i % 5], slots, StatusEnum.READY, "romanized"))
        items["CHECK_APPLICATION_STATUS"].append((mix_templates[i % 5], slots, StatusEnum.READY, "mixed_script"))
        items["CHECK_APPLICATION_STATUS"].append((nat_templates[i % 5], slots, StatusEnum.READY, "native_script"))

    # 4. REGISTER_COMPLAINT
    for i in range(15):
        cat, desc_ro, desc_mix, desc_hi = _COMPLAINTS_HI[i % len(_COMPLAINTS_HI)]
        loc, loc_ro, loc_hi = _LOCATIONS_HI[i % len(_LOCATIONS_HI)]
        ro_templates = [
            f"{loc_ro} mein {desc_ro}, complaint register karo",
            f"Complaint darj karni hai, {desc_ro} in {loc_ro}",
            f"File a complaint for {desc_ro} at {loc_ro}",
            f"{loc_ro} mein {desc_ro}, shikayat likho",
            f"Lodge complaint: {desc_ro} near {loc_ro}",
        ]
        mix_templates = [
            f"{loc_ro} में {desc_mix}, complaint register करो",
            f"Complaint दर्ज करनी है, {loc_hi} में {desc_mix}",
            f"{loc_hi} में {desc_ro}, complaint करो",
            f"मेरी complaint लिखो, {loc_ro} में {desc_hi}",
            f"{loc_ro} area में {desc_mix} की शिकायत दर्ज करो",
        ]
        nat_templates = [
            f"{loc_hi} में {desc_hi}, शिकायत दर्ज करो",
            f"कंप्लेंट रजिस्टर करनी है, {loc_hi} में {desc_hi}",
            f"{loc_hi} में {desc_hi}, कृपया शिकायत लिखें",
            f"मेरी शिकायत दर्ज कीजिए, {loc_hi} में {desc_hi}",
            f"{loc_hi} इलाके में {desc_hi} की शिकायत है",
        ]
        slots = {"complaint_category": cat, "location": loc}
        items["REGISTER_COMPLAINT"].append((ro_templates[i % 5], slots, StatusEnum.CONFIRM, "romanized"))
        items["REGISTER_COMPLAINT"].append((mix_templates[i % 5], slots, StatusEnum.CONFIRM, "mixed_script"))
        items["REGISTER_COMPLAINT"].append((nat_templates[i % 5], slots, StatusEnum.CONFIRM, "native_script"))

    # 5. BOOK_APPOINTMENT
    for i in range(15):
        svc, svc_en, svc_ro, svc_hi = _SERVICES_HI[i % len(_SERVICES_HI)]
        d_iso, d_en, d_hi = _DATES_HI[i % len(_DATES_HI)]
        ro_templates = [
            f"{d_en} ke liye {svc_en} appointment book karo",
            f"Book an appointment on {d_en} for {svc_ro}",
            f"Mujhe {d_en} ko {svc_en} office ka slot book karna hai",
            f"Schedule {svc_en} appointment for {d_en}",
            f"{svc_ro} ke liye {d_en} ka appointment chahiye",
        ]
        mix_templates = [
            f"{d_en} के लिए {svc_en} appointment book करो",
            f"मुझे {d_hi} को {svc_en} appointment लेना है",
            f"{svc_hi} office में {d_en} का slot book करो",
            f"{d_hi} के लिए {svc_en} appointment schedule करो",
            f"{svc_en} का appointment {d_hi} को बुक करना है",
        ]
        nat_templates = [
            f"{d_hi} के लिए {svc_hi} अपॉइंटमेंट बुक करो",
            f"मुझे {d_hi} को {svc_hi} का अपॉइंटमेंट लेना है",
            f"{svc_hi} विभाग में {d_hi} का अपॉइंटमेंट बुक कीजिए",
            f"{d_hi} के लिए अपॉइंटमेंट तय करो",
            f"कृपया {d_hi} को मेरा {svc_hi} अपॉइंटमेंट बुक करें",
        ]
        slots = {"date": d_iso, "service": svc}
        items["BOOK_APPOINTMENT"].append((ro_templates[i % 5], slots, StatusEnum.CONFIRM, "romanized"))
        items["BOOK_APPOINTMENT"].append((mix_templates[i % 5], slots, StatusEnum.CONFIRM, "mixed_script"))
        items["BOOK_APPOINTMENT"].append((nat_templates[i % 5], slots, StatusEnum.CONFIRM, "native_script"))

    # 6. CANCEL_APPOINTMENT
    for i in range(15):
        aid = _APT_IDS[i % len(_APT_IDS)]
        d_iso, d_en, d_hi = _DATES_HI[i % len(_DATES_HI)]
        ro_templates = [
            f"Mera appointment {aid} cancel karo",
            f"Cancel appointment id {aid}",
            f"{d_en} wala appointment cancel karna hai",
            f"Booking {aid} cancel kar do please",
            f"Meri {d_en} ki appointment radd karo",
        ]
        mix_templates = [
            f"मेरा appointment {aid} cancel करो",
            f"Appointment id {aid} cancel करना है",
            f"{d_hi} वाला appointment cancel कर दो",
            f"मेरी booking {aid} रद्द करो",
            f"{d_en} का appointment cancel कीजिए",
        ]
        nat_templates = [
            f"मेरा अपॉइंटमेंट {aid} कैंसिल करो",
            f"अपॉइंटमेंट संख्या {aid} रद्द करना है",
            f"{d_hi} का अपॉइंटमेंट कैंसिल कर दो",
            f"मेरी बुकिंग {aid} रद्द कीजिए",
            f"कृपया अपॉइंटमेंट {aid} को कैंसिल करें",
        ]
        slots = {"appointment_id": aid} if i % 2 == 0 else {"date": d_iso}
        items["CANCEL_APPOINTMENT"].append((ro_templates[i % 5], slots, StatusEnum.CONFIRM, "romanized"))
        items["CANCEL_APPOINTMENT"].append((mix_templates[i % 5], slots, StatusEnum.CONFIRM, "mixed_script"))
        items["CANCEL_APPOINTMENT"].append((nat_templates[i % 5], slots, StatusEnum.CONFIRM, "native_script"))

    # 7. FIND_OFFICE
    for i in range(15):
        svc, svc_en, svc_ro, svc_hi = _SERVICES_HI[i % len(_SERVICES_HI)]
        loc, loc_ro, loc_hi = _LOCATIONS_HI[i % len(_LOCATIONS_HI)]
        ro_templates = [
            f"{loc_ro} ke paas nearest {svc_en} office kahan hai",
            f"Find {svc_en} service office near {loc_ro}",
            f"{loc_ro} mein {svc_ro} office ka address batao",
            f"Nearest civic office in {loc_ro}",
            f"{loc_ro} ka {svc_en} center kahan par hai",
        ]
        mix_templates = [
            f"{loc_ro} के पास nearest {svc_en} office कहाँ है",
            f"{loc_hi} में {svc_en} service office बताओ",
            f"Find करो {svc_hi} office near {loc_ro}",
            f"{loc_ro} का {svc_hi} center कहाँ पर है",
            f"{loc_hi} के नजदीक {svc_en} office का पता बताओ",
        ]
        nat_templates = [
            f"{loc_hi} के पास नजदीकी {svc_hi} ऑफिस कहाँ है",
            f"{loc_hi} में {svc_hi} सर्विस ऑफिस का पता बताओ",
            f"{loc_hi} का {svc_hi} केंद्र कहाँ स्थित है",
            f"मुझे {loc_hi} के पास {svc_hi} ऑफिस खोजना है",
            f"कृपया {loc_hi} में नजदीकी ऑफिस बताइए",
        ]
        slots = {"location": loc, "service": svc}
        items["FIND_OFFICE"].append((ro_templates[i % 5], slots, StatusEnum.READY, "romanized"))
        items["FIND_OFFICE"].append((mix_templates[i % 5], slots, StatusEnum.READY, "mixed_script"))
        items["FIND_OFFICE"].append((nat_templates[i % 5], slots, StatusEnum.READY, "native_script"))

    # 8. HELP
    help_ro = [
        "Tum kya kya kar sakte ho?",
        "Help chahiye, kya services available hain?",
        "Mujhe madad chahiye, kaise use karun?",
        "What can you do for me?",
        "Kaun kaun se kaam ho sakte hain yahan?",
        "Please help me with supported commands",
        "Kya aap examples bata sakte ho?",
        "Main is assistant se kya pooch sakta hoon?",
        "Madad karo, options dikhao",
        "Service list aur help dikhao",
        "Mujhe samjhao yeh kaise kaam karta hai",
        "Supported actions kya hain?",
        "Help please, guide me",
        "Kya kya facilities hain ismein?",
        "Batao main kya kya check kar sakta hoon",
    ]
    help_mix = [
        "तुम क्या क्या कर सकते हो?",
        "Help चाहिए, कौन सी services हैं?",
        "मुझे मदद चाहिए, कैसे use करूँ?",
        "Supported actions क्या हैं बताओ",
        "Please help करो, options दिखाओ",
        "मैं इस assistant से क्या कर सकता हूँ?",
        "Examples बताओ क्या क्या हो सकता है",
        "Service list और help दिखाओ",
        "मदद करो, guide me please",
        "यहाँ कौन से काम हो सकते हैं?",
        "मुझे बताओ how to use this",
        "क्या क्या features हैं इसमें?",
        "Help दिखाओ कृपया",
        "मैं बिल या complaint कैसे करूँ, मदद करो",
        "बताइए आप क्या मदद कर सकते हैं",
    ]
    help_nat = [
        "आप क्या क्या कर सकते हैं?",
        "कृपया मेरी मदद करें, कौन सी सेवाएँ उपलब्ध हैं?",
        "सहायता चाहिए, यह कैसे काम करता है?",
        "मुझे बताइए कि मैं यहाँ क्या कर सकता हूँ?",
        "सभी उपलब्ध विकल्प और उदाहरण दिखाइए",
        "मदद कीजिए, मुझे जानकारी चाहिए",
        "आप किन कामों में सहायता कर सकते हैं?",
        "कृपया सहायता सूची दिखाएं",
        "इस सेवा का उपयोग कैसे करें?",
        "उपलब्ध सेवाओं की जानकारी दीजिए",
        "मुझे कुछ उदाहरण बताइए",
        "सहायता प्रदान करें",
        "क्या आप मेरी मदद कर सकते हैं?",
        "मैं यहाँ कौन कौन से काम कर सकता हूँ?",
        "सारी सुविधाओं के बारे में बताएं",
    ]
    for i in range(15):
        items["HELP"].append((help_ro[i], {}, StatusEnum.READY, "romanized"))
        items["HELP"].append((help_mix[i], {}, StatusEnum.READY, "mixed_script"))
        items["HELP"].append((help_nat[i], {}, StatusEnum.READY, "native_script"))

    # 9. UNKNOWN (hard negatives + out-of-scope)
    unk_ro = [
        "Is mahine electricity bill itna zyada kyun aaya?",
        "Bijli kab tak aayegi hamare area mein?",
        "Paani aane ka timing kya hai subah?",
        "Service office kitne baje khulta hai aur kab band hota hai?",
        "Electricity per unit rate kya chal raha hai?",
        "Property tax calculate karne ka formula kya hai?",
        "Gas cylinder ki subsidy bank mein kab aati hai?",
        "Aaj ka mausam kaisa rahega?",
        "Hello namaste, aap kaise ho?",
        "Kal cricket match kaun jeeta?",
        "Mujhe train ticket book karni hai Delhi ke liye",
        "Naya electricity meter lagwane ke liye kya documents chahiye?",
        "Water quality test report kahan milti hai?",
        "Aaj Hyderabad mein baarish hogi kya?",
        "Pizza order karna hai ghar ke liye",
    ]
    unk_mix = [
        "इस महीने electricity bill इतना ज्यादा क्यों आया?",
        "बिजली कब आएगी हमारे area में?",
        "पानी आने का timing क्या है सुबह?",
        "Service office कितने बजे खुलता है?",
        "Electricity का per unit rate क्या है?",
        "Property tax के rules क्या हैं?",
        "Gas subsidy कब आती है account में?",
        "आज का weather कैसा है?",
        "Hello नमस्ते, कैसे हो आप?",
        "Cricket score क्या हुआ आज?",
        "मुझे flight ticket book करनी है",
        "नया meter लगवाने में कितने दिन लगते हैं?",
        "Date और time क्या हुआ है अभी?",
        "आज बारिश होगी क्या Delhi में?",
        "Online shopping order track करना है",
    ]
    unk_nat = [
        "इस महीने बिजली का बिल इतना ज्यादा क्यों आया है?",
        "हमारे इलाके में बिजली कब आएगी?",
        "सुबह पानी आने का समय क्या है?",
        "सरकारी कार्यालय कितने बजे खुलता है?",
        "बिजली की प्रति यूनिट दर क्या है?",
        "संपत्ति कर की गणना कैसे की जाती है?",
        "गैस सब्सिडी खाते में कब आती है?",
        "आज मौसम कैसा रहेगा?",
        "नमस्ते, आप कैसे हैं?",
        "कल का क्रिकेट मैच किसने जीता?",
        "मुझे दिल्ली जाने की ट्रेन का समय बताओ",
        "नया कनेक्शन लेने के लिए क्या दस्तावेज चाहिए?",
        "अभी समय क्या हुआ है?",
        "क्या आज बारिश होने की संभावना है?",
        "मेरे बैंक खाते का बैलेंस बताओ",
    ]
    for i in range(15):
        items["UNKNOWN"].append((unk_ro[i], {}, StatusEnum.UNKNOWN, "romanized"))
        items["UNKNOWN"].append((unk_mix[i], {}, StatusEnum.UNKNOWN, "mixed_script"))
        items["UNKNOWN"].append((unk_nat[i], {}, StatusEnum.UNKNOWN, "native_script"))

    return items


def _build_te_en_items() -> dict[str, list[tuple[str, dict[str, Any], StatusEnum, str]]]:
    items: dict[str, list[tuple[str, dict[str, Any], StatusEnum, str]]] = {
        "CHECK_BILL": [],
        "PAY_BILL": [],
        "CHECK_APPLICATION_STATUS": [],
        "REGISTER_COMPLAINT": [],
        "BOOK_APPOINTMENT": [],
        "CANCEL_APPOINTMENT": [],
        "FIND_OFFICE": [],
        "HELP": [],
        "UNKNOWN": [],
    }

    # 1. CHECK_BILL
    for i in range(15):
        svc, svc_en, svc_ro, svc_te = _SERVICES_TE[i % len(_SERVICES_TE)]
        cid, cid_spoken = _CONSUMER_IDS[i % len(_CONSUMER_IDS)]
        ro_templates = [
            f"Na {svc_ro} bill check cheyyi",
            f"Ee nela {svc_en} bill entha vachindi?",
            f"Consumer number {cid} {svc_en} bill chudali",
            f"Check {svc_en} bill amount for {cid_spoken}",
            f"Naaku {svc_ro} bill enta undo cheppu",
        ]
        mix_templates = [
            f"నా {svc_en} bill amount check చెయ్యి",
            f"ఈ నెల {svc_en} bill ఎంత వచ్చింది?",
            f"Consumer number {cid} {svc_te} bill చూడాలి",
            f"నా {svc_te} bill check చెయ్యండి",
            f"{svc_en} bill ఎంత ఉందో చెప్పు {cid}",
        ]
        nat_templates = [
            f"నా {svc_te} బిల్ చెక్ చెయ్యి",
            f"ఈ నెల {svc_te} బిల్ ఎంత వచ్చింది?",
            f"కన్స్యూమర్ నంబర్ {cid} {svc_te} బిల్ చూడాలి",
            f"దయచేసి నా {svc_te} బిల్ వివరాలు చెప్పండి",
            f"నా {svc_te} బిల్ మొత్తం ఎంత ఉందో చూపించు",
        ]
        slots = {"service": svc} if i % 2 == 0 else {"service": svc, "consumer_id": cid}
        items["CHECK_BILL"].append((ro_templates[i % 5], slots, StatusEnum.READY, "romanized"))
        items["CHECK_BILL"].append((mix_templates[i % 5], slots, StatusEnum.READY, "mixed_script"))
        items["CHECK_BILL"].append((nat_templates[i % 5], slots, StatusEnum.READY, "native_script"))

    # 2. PAY_BILL
    for i in range(15):
        svc, svc_en, svc_ro, svc_te = _SERVICES_TE[i % len(_SERVICES_TE)]
        cid, cid_spoken = _CONSUMER_IDS[i % len(_CONSUMER_IDS)]
        ro_templates = [
            f"Na {svc_ro} bill pay cheyyi consumer number {cid}",
            f"{svc_en} bill kattali number {cid_spoken}",
            f"Consumer id {cid} {svc_en} bill payment cheyali",
            f"Pay {svc_en} bill for {cid}",
            f"Na {svc_ro} bill katteyi {cid}",
        ]
        mix_templates = [
            f"నా {svc_en} bill pay చెయ్యి consumer number {cid}",
            f"{svc_te} bill కట్టాలి number {cid}",
            f"Consumer id {cid} {svc_en} bill payment చేయాలి",
            f"నా {svc_en} bill కట్టేయి {cid_spoken}",
            f"{svc_te} bill pay చేయండి {cid}",
        ]
        nat_templates = [
            f"నా {svc_te} బిల్ పే చెయ్యి నంబర్ {cid}",
            f"{svc_te} బిల్ కట్టాలి కన్స్యూమర్ నంబర్ {cid}",
            f"నంబర్ {cid} {svc_te} బిల్ జమ చేయాలి",
            f"దయచేసి నా {svc_te} బిల్ కట్టండి {cid}",
            f"{svc_te} బిల్ చెల్లింపు చేయండి {cid}",
        ]
        slots = {"service": svc, "consumer_id": cid}
        items["PAY_BILL"].append((ro_templates[i % 5], slots, StatusEnum.CONFIRM, "romanized"))
        items["PAY_BILL"].append((mix_templates[i % 5], slots, StatusEnum.CONFIRM, "mixed_script"))
        items["PAY_BILL"].append((nat_templates[i % 5], slots, StatusEnum.CONFIRM, "native_script"))

    # 3. CHECK_APPLICATION_STATUS
    for i in range(15):
        aid = _APP_IDS[i % len(_APP_IDS)]
        ro_templates = [
            f"Na application {aid} status check cheyyi",
            f"Application {aid} status enti?",
            f"Track application number {aid}",
            f"Application id {aid} ekkada varaku vachindi",
            f"Check status for application {aid}",
        ]
        mix_templates = [
            f"నా application {aid} status check చెయ్యి",
            f"Application {aid} status ఏంటి?",
            f"Track చెయ్యి application {aid}",
            f"Application id {aid} స్టేటస్ చెప్పు",
            f"నా application {aid} ఎక్కడ వరకు వచ్చింది",
        ]
        nat_templates = [
            f"నా అప్లికేషన్ {aid} స్టేటస్ చెక్ చెయ్యి",
            f"అప్లికేషన్ నంబర్ {aid} స్థితి ఏంటి?",
            f"నా దరఖాస్తు {aid} ఎక్కడ వరకు వచ్చింది?",
            f"దయచేసి అప్లికేషన్ {aid} స్టేటస్ చెప్పండి",
            f"అప్లికేషన్ {aid} వివరాలు చూడాలి",
        ]
        slots = {"application_id": aid}
        items["CHECK_APPLICATION_STATUS"].append((ro_templates[i % 5], slots, StatusEnum.READY, "romanized"))
        items["CHECK_APPLICATION_STATUS"].append((mix_templates[i % 5], slots, StatusEnum.READY, "mixed_script"))
        items["CHECK_APPLICATION_STATUS"].append((nat_templates[i % 5], slots, StatusEnum.READY, "native_script"))

    # 4. REGISTER_COMPLAINT
    for i in range(15):
        cat, desc_ro, desc_mix, desc_te = _COMPLAINTS_TE[i % len(_COMPLAINTS_TE)]
        loc, loc_ro, loc_te = _LOCATIONS_TE[i % len(_LOCATIONS_TE)]
        ro_templates = [
            f"{loc_ro} lo {desc_ro}, complaint register cheyyi",
            f"Complaint pettali, {desc_ro} in {loc_ro}",
            f"File complaint for {desc_ro} at {loc_ro}",
            f"{loc_ro} lo {desc_ro}, complaint ivvu",
            f"Lodge a complaint: {desc_ro} near {loc_ro}",
        ]
        mix_templates = [
            f"{loc_ro} లో {desc_mix}, complaint register చెయ్యి",
            f"Complaint పెట్టాలి, {loc_te} లో {desc_mix}",
            f"{loc_te} లో {desc_ro}, complaint చెయ్యి",
            f"నా complaint రాయండి, {loc_ro} లో {desc_te}",
            f"{loc_ro} area లో {desc_mix} గురించి ఫిర్యాదు చెయ్యి",
        ]
        nat_templates = [
            f"{loc_te} లో {desc_te}, కంప్లైంట్ రిజిస్టర్ చెయ్యి",
            f"ఫిర్యాదు నమోదు చేయాలి, {loc_te} లో {desc_te}",
            f"{loc_te} లో {desc_te}, దయచేసి కంప్లైంట్ పెట్టండి",
            f"నా ఫిర్యాదు రాయండి, {loc_te} లో {desc_te}",
            f"{loc_te} ప్రాంతంలో {desc_te} అని కంప్లైంట్ ఇవ్వాలి",
        ]
        slots = {"complaint_category": cat, "location": loc}
        items["REGISTER_COMPLAINT"].append((ro_templates[i % 5], slots, StatusEnum.CONFIRM, "romanized"))
        items["REGISTER_COMPLAINT"].append((mix_templates[i % 5], slots, StatusEnum.CONFIRM, "mixed_script"))
        items["REGISTER_COMPLAINT"].append((nat_templates[i % 5], slots, StatusEnum.CONFIRM, "native_script"))

    # 5. BOOK_APPOINTMENT
    for i in range(15):
        svc, svc_en, svc_ro, svc_te = _SERVICES_TE[i % len(_SERVICES_TE)]
        d_iso, d_ro, d_te = _DATES_TE[i % len(_DATES_TE)]
        ro_templates = [
            f"{d_ro} ki {svc_en} appointment book cheyyi",
            f"Book {svc_en} appointment on {d_ro}",
            f"Naaku {d_ro} {svc_ro} office slot book cheyali",
            f"Schedule an appointment for {svc_en} on {d_ro}",
            f"{svc_ro} kosam {d_ro} appointment kavali",
        ]
        mix_templates = [
            f"{d_ro} కి {svc_en} appointment book చెయ్యి",
            f"నాకు {d_te} {svc_en} appointment కావాలి",
            f"{svc_te} office లో {d_ro} slot book చెయ్యండి",
            f"{d_te} కోసం {svc_en} appointment schedule చెయ్యి",
            f"{svc_en} appointment {d_te} కి బుక్ చేయాలి",
        ]
        nat_templates = [
            f"{d_te} కి {svc_te} అపాయింట్మెంట్ బుక్ చెయ్యి",
            f"నాకు {d_te} {svc_te} అపాయింట్మెంట్ కావాలి",
            f"{svc_te} కార్యాలయంలో {d_te} అపాయింట్మెంట్ బుక్ చేయండి",
            f"{d_te} కోసం అపాయింట్మెంట్ షెడ్యూల్ చెయ్యి",
            f"దయచేసి {d_te} నా {svc_te} అపాయింట్మెంట్ బుక్ చేయండి",
        ]
        slots = {"date": d_iso, "service": svc}
        items["BOOK_APPOINTMENT"].append((ro_templates[i % 5], slots, StatusEnum.CONFIRM, "romanized"))
        items["BOOK_APPOINTMENT"].append((mix_templates[i % 5], slots, StatusEnum.CONFIRM, "mixed_script"))
        items["BOOK_APPOINTMENT"].append((nat_templates[i % 5], slots, StatusEnum.CONFIRM, "native_script"))

    # 6. CANCEL_APPOINTMENT
    for i in range(15):
        aid = _APT_IDS[i % len(_APT_IDS)]
        d_iso, d_ro, d_te = _DATES_TE[i % len(_DATES_TE)]
        ro_templates = [
            f"Na appointment {aid} cancel cheyyi",
            f"Cancel appointment id {aid}",
            f"{d_ro} unna appointment cancel cheyali",
            f"Booking {aid} cancel cheseyandi please",
            f"Na {d_ro} appointment raddhu cheyyi",
        ]
        mix_templates = [
            f"నా appointment {aid} cancel చెయ్యి",
            f"Appointment id {aid} cancel చేయాలి",
            f"{d_te} ఉన్న appointment cancel చేసేయండి",
            f"నా booking {aid} క్యాన్సిల్ చెయ్యి",
            f"{d_ro} appointment cancel చేయండి",
        ]
        nat_templates = [
            f"నా అపాయింట్మెంట్ {aid} క్యాన్సిల్ చెయ్యి",
            f"అపాయింట్మెంట్ నంబర్ {aid} రద్దు చేయాలి",
            f"{d_te} నాటి అపాయింట్మెంట్ క్యాన్సిల్ చేయండి",
            f"నా బుకింగ్ {aid} రద్దు చెయ్యి",
            f"దయచేసి అపాయింట్మెంట్ {aid} క్యాన్సిల్ చేయండి",
        ]
        slots = {"appointment_id": aid} if i % 2 == 0 else {"date": d_iso}
        items["CANCEL_APPOINTMENT"].append((ro_templates[i % 5], slots, StatusEnum.CONFIRM, "romanized"))
        items["CANCEL_APPOINTMENT"].append((mix_templates[i % 5], slots, StatusEnum.CONFIRM, "mixed_script"))
        items["CANCEL_APPOINTMENT"].append((nat_templates[i % 5], slots, StatusEnum.CONFIRM, "native_script"))

    # 7. FIND_OFFICE
    for i in range(15):
        svc, svc_en, svc_ro, svc_te = _SERVICES_TE[i % len(_SERVICES_TE)]
        loc, loc_ro, loc_te = _LOCATIONS_TE[i % len(_LOCATIONS_TE)]
        ro_templates = [
            f"{loc_ro} daggara nearest {svc_en} office ekkada undi?",
            f"Find {svc_en} service office near {loc_ro}",
            f"{loc_ro} lo {svc_ro} office address cheppu",
            f"Nearest civic service center in {loc_ro}",
            f"{loc_ro} {svc_en} center ekkada?",
        ]
        mix_templates = [
            f"{loc_ro} దగ్గర nearest {svc_en} office ఎక్కడ ఉంది?",
            f"{loc_te} లో {svc_en} service office చెప్పు",
            f"Find చెయ్యి {svc_te} office near {loc_ro}",
            f"{loc_ro} {svc_te} center ఎక్కడ?",
            f"{loc_te} దగ్గరలో {svc_en} office address చెప్పండి",
        ]
        nat_templates = [
            f"{loc_te} దగ్గర సమీప {svc_te} ఆఫీస్ ఎక్కడ ఉంది?",
            f"{loc_te} లో {svc_te} సర్వీస్ ఆఫీస్ చిరునామా చెప్పండి",
            f"{loc_te} {svc_te} కేంద్రం ఎక్కడ ఉంది?",
            f"నాకు {loc_te} దగ్గర {svc_te} ఆఫీస్ కావాలి",
            f"దయచేసి {loc_te} లో దగ్గరి ఆఫీస్ ఎక్కడో చెప్పండి",
        ]
        slots = {"location": loc, "service": svc}
        items["FIND_OFFICE"].append((ro_templates[i % 5], slots, StatusEnum.READY, "romanized"))
        items["FIND_OFFICE"].append((mix_templates[i % 5], slots, StatusEnum.READY, "mixed_script"))
        items["FIND_OFFICE"].append((nat_templates[i % 5], slots, StatusEnum.READY, "native_script"))

    # 8. HELP
    help_ro = [
        "Meeru em cheyagalavu?",
        "Help kavali, em services unnayi?",
        "Naaku sahayam kavali, ela vadali?",
        "What can you do for me?",
        "Ikkada em em panulu cheyochu?",
        "Please help me with supported commands",
        "Konni examples cheppagalava?",
        "Nenu ee assistant tho em adagochu?",
        "Sahayam cheyyi, options chupinchu",
        "Service list mariyu help chupinchu",
        "Idi ela pani chestundo cheppu",
        "Supported actions enti?",
        "Help please, guide me",
        "Deentlo em em facilities unnayi?",
        "Nenu ikkada em em check cheyochu?",
    ]
    help_mix = [
        "మీరు em చేయగలరు?",
        "Help కావాలి, ఏ services ఉన్నాయి?",
        "నాకు సహాయం కావాలి, ఎలా use చేయాలి?",
        "Supported actions ఏంటి చెప్పు",
        "Please help చెయ్యి, options చూపించు",
        "నేను ఈ assistant తో ఏం చేయగలను?",
        "Examples చెప్పు ఏం చేయొచ్చో",
        "Service list మరియు help చూపించు",
        "సహాయం చెయ్యండి, guide me please",
        "ఇక్కడ ఏ ఏ పనులు చేయొచ్చు?",
        "నాకు చెప్పు how to use this",
        "ఏ ఏ features ఉన్నాయి ఇందులో?",
        "Help చూపించు దయచేసి",
        "బిల్ లేదా complaint ఎలా చేయాలి, సహాయం చెయ్యి",
        "మీరు ఏ సహాయం చేయగలరో చెప్పండి",
    ]
    help_nat = [
        "మీరు ఏమేమి చేయగలరు?",
        "దయచేసి సహాయం చేయండి, ఏ సేవలు అందుబాటులో ఉన్నాయి?",
        "సహాయం కావాలి, ఇది ఎలా పనిచేస్తుంది?",
        "నేను ఇక్కడ ఏం చేయగలనో చెప్పండి",
        "అందుబాటులో ఉన్న అన్ని సేవలు మరియు ఉదాహరణలు చూపించండి",
        "సహాయం చేయండి, నాకు వివరాలు కావాలి",
        "మీరు ఏ పనులలో సహాయం చేయగలరు?",
        "దయచేసి సహాయ జాబితా చూపించండి",
        "ఈ సేవను ఎలా ఉపయోగించాలి?",
        "అందుబాటులో ఉన్న సేవల సమాచారం ఇవ్వండి",
        "నాకు కొన్ని ఉదాహరణలు చెప్పండి",
        "సహాయం అందించండి",
        "మీరు నాకు సహాయం చేయగలరా?",
        "నేను ఇక్కడ ఏ ఏ పనులు చేయవచ్చు?",
        "అన్ని సదుపాయాల గురించి చెప్పండి",
    ]
    for i in range(15):
        items["HELP"].append((help_ro[i], {}, StatusEnum.READY, "romanized"))
        items["HELP"].append((mix_mix := help_mix[i], {}, StatusEnum.READY, "mixed_script"))
        items["HELP"].append((help_nat[i], {}, StatusEnum.READY, "native_script"))

    # 9. UNKNOWN
    unk_ro = [
        "Ee nela current bill enduku inta ekkuva vachindi?",
        "Ma area lo current eppudu vastundi?",
        "Udayam neellu vache timings enti?",
        "Service office enni gantalki open chestaru?",
        "Electricity per unit rate entha undi?",
        "Property tax calculate chese formula enti?",
        "Gas cylinder subsidy bank lo eppudu padutundi?",
        "Eroju weather ela undi?",
        "Hello namaskaram, ela unnaru?",
        "Ninna cricket match evaru gelicharu?",
        "Naaku Vijayawada ki train ticket book cheyali",
        "Kotha electricity meter kosam em documents kavali?",
        "Water quality test report ekkada dorukutundi?",
        "Eroju Hyderabad lo varsham padutunda?",
        "Dinner ki biryani order cheyali",
    ]
    unk_mix = [
        "ఈ నెల electricity bill ఎందుకు ఇంత ఎక్కువ వచ్చింది?",
        "మా area లో కరెంట్ ఎప్పుడు వస్తుంది?",
        "ఉదయం నీళ్ళు వచ్చే timing ఏంటి?",
        "Service office ఎన్ని గంటలకు open అవుతుంది?",
        "Electricity per unit rate ఎంత ఉంది?",
        "Property tax rules ఏంటి?",
        "Gas subsidy account లో ఎప్పుడు వస్తుంది?",
        "ఈరోజు weather ఎలా ఉంది?",
        "Hello నమస్తే, ఎలా ఉన్నారు?",
        "Cricket score ఏమైంది ఈరోజు?",
        "నాకు flight ticket book చేయాలి",
        "కొత్త meter తీసుకోవడానికి ఎన్ని రోజులు పడుతుంది?",
        "ఇప్పుడు time ఎంత అయింది?",
        "ఈరోజు వర్షం పడుతుందా Hyderabad లో?",
        "Online shopping order track చేయాలి",
    ]
    unk_nat = [
        "ఈ నెల కరెంట్ బిల్ ఇంత ఎక్కువ ఎందుకు వచ్చింది?",
        "మా ప్రాంతంలో కరెంట్ ఎప్పుడు వస్తుంది?",
        "ఉదయం మంచినీళ్ళు వచ్చే సమయం ఏమిటి?",
        "ప్రభుత్వ కార్యాలయం ఎన్ని గంటలకు తెరుస్తారు?",
        "విద్యుత్ యూనిట్ ధర ఎంత ఉంది?",
        "ఇంటి పన్ను ఎలా లెక్కిస్తారు?",
        "గ్యాస్ సబ్సిడీ ఖాతాలో ఎప్పుడు జమ అవుతుంది?",
        "ఈరోజు వాతావరణం ఎలా ఉంటుంది?",
        "నమస్కారం, మీరు ఎలా ఉన్నారు?",
        "నిన్నటి క్రికెట్ మ్యాచ్ ఎవరు గెలిచారు?",
        "నాకు విశాఖపట్నం రైలు సమయం చెప్పండి",
        "కొత్త కనెక్షన్ తీసుకోవడానికి ఏ పత్రాలు కావాలి?",
        "ఇప్పుడు సమయం ఎంత అయింది?",
        "ఈరోజు వర్షం పడే అవకాశం ఉందా?",
        "నా బ్యాంక్ ఖాతా బ్యాలెన్స్ చెప్పండి",
    ]
    for i in range(15):
        items["UNKNOWN"].append((unk_ro[i], {}, StatusEnum.UNKNOWN, "romanized"))
        items["UNKNOWN"].append((unk_mix[i], {}, StatusEnum.UNKNOWN, "mixed_script"))
        items["UNKNOWN"].append((unk_nat[i], {}, StatusEnum.UNKNOWN, "native_script"))

    return items


def _build_sample_records() -> list[dict[str, Any]]:
    samples = [
        (
            "hi-en",
            "CHECK_BILL",
            "Mera bijli bill check karo",
            {"service": "electricity"},
            StatusEnum.READY,
            [],
            "clean_text",
        ),
        (
            "te-en",
            "PAY_BILL",
            "Na water bill pay cheyyi consumer number zero zero four five two one",
            {"service": "water", "consumer_id": "004521"},
            StatusEnum.CONFIRM,
            [],
            "leading_zero_spoken",
        ),
        (
            "hi-en",
            "BOOK_APPOINTMENT",
            "Electricity appointment book karo kal—nahi nahi, next Monday ke liye",
            {"service": "electricity", "date": "2026-12-28"},
            StatusEnum.CONFIRM,
            [],
            "self_correction",
        ),
        (
            "hi-en",
            "REGISTER_COMPLAINT",
            "Madhapur mein subah se paani nahi aa raha hai, complaint register karo",
            {"complaint_category": "water_supply", "location": "Madhapur"},
            StatusEnum.CONFIRM,
            [],
            "fault_description_not_negation",
        ),
        (
            "hi-en",
            "CHECK_BILL",
            "Bill pay mat karna, sirf electricity amount check karo",
            {"service": "electricity"},
            StatusEnum.READY,
            ["PAY_BILL"],
            "negation",
        ),
        (
            "te-en",
            "FIND_OFFICE",
            "Nearest water service office ekkada undi?",
            {"service": "water"},
            StatusEnum.CLARIFY,
            [],
            "missing_location",
        ),
        (
            "hi-en",
            "UNKNOWN",
            "Is mahine electricity bill itna zyada kyun aaya aur aaj mausam kaisa hai?",
            {},
            StatusEnum.UNKNOWN,
            [],
            "hard_negative",
        ),
        (
            "te-en",
            "CHECK_APPLICATION_STATUS",
            "నా application APP-0042 status check చెయ్యి",
            {"application_id": "APP-0042"},
            StatusEnum.READY,
            [],
            "mixed_script",
        ),
        (
            "te-en",
            "CANCEL_APPOINTMENT",
            "Na appointment APT-009 cancel cheyyi",
            {"appointment_id": "APT-009"},
            StatusEnum.CONFIRM,
            [],
            "clean_text",
        ),
        (
            "hi-en",
            "HELP",
            "Tum kya kya kar sakte ho? Help chahiye",
            {},
            StatusEnum.READY,
            [],
            "clean_text",
        ),
    ]
    out: list[dict[str, Any]] = []
    for idx, (lp, intent, text, slots, status, neg, cond) in enumerate(samples, start=1):
        out.append(
            _make_record(
                idx=idx,
                split="sample",
                language_pair=lp,
                intent=intent,
                transcript=text,
                slots=slots,
                expected_status=status,
                condition=cond,
                negated_actions=neg,
            )
        )
    return out


def main() -> None:
    data_dir = _REPO_ROOT / "data"
    data_dir.mkdir(parents=True, exist_ok=True)

    hi_items = _build_hi_en_items()
    te_items = _build_te_en_items()

    records: list[dict[str, Any]] = []
    for lp, bucket in (("hi-en", hi_items), ("te-en", te_items)):
        for intent, entries in bucket.items():
            assert len(entries) >= 35, f"{lp} {intent} has {len(entries)} < 35"
            for idx, (text, slots, status, cond) in enumerate(entries, start=1):
                records.append(
                    _make_record(
                        idx=idx,
                        split="train",
                        language_pair=lp,
                        intent=intent,
                        transcript=text,
                        slots=slots,
                        expected_status=status,
                        condition=cond,
                    )
                )

    rng = random.Random(42)
    rng.shuffle(records)

    train_path = data_dir / "train_text.jsonl"
    with train_path.open("w", encoding="utf-8") as fh:
        for rec in records:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    sample_records = _build_sample_records()
    sample_path = data_dir / "sample.jsonl"
    with sample_path.open("w", encoding="utf-8") as fh:
        for rec in sample_records:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    print(f"Wrote {len(records)} records to {train_path}")
    print(f"Wrote {len(sample_records)} records to {sample_path}")


if __name__ == "__main__":
    main()
