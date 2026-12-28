"""Drafts written confirmation letters from fixed paragraphs. Numbers and blanks are filled in by code.

The Tamil is written by hand and approved by Aakash. For other languages, only the fixed English paragraphs are sent to
Sarvam Translate, once per language, and saved in recordings/. CORRECTIONS mends the mistakes we found in them.
A letter falls back to English only if a translation is missing, drops or changes a blank, or is not in the target script.
"""
import re
from collections import Counter

from engine.planner import band, needs
from engine.session import family_cover
from sarvam.client import NotRecorded, Sarvam
from sarvam.wording import rupees

UNKNOWN = "[what the condition is]"
PART_OF = {"combine": "joins", "part_release": "frees", "take_jewel": "takes"}  # a paragraph that rests on a lender's yes
BLANK = re.compile(r"\{\d+\}")

LANGUAGES = {
    "ta-IN": ("Tamil", "ta", re.compile(r"[\u0B80-\u0BFF]")),
    "hi-IN": ("Hindi", "hi", re.compile(r"[\u0900-\u097F]")),
    "te-IN": ("Telugu", "te", re.compile(r"[\u0C00-\u0C7F]")),
    "kn-IN": ("Kannada", "kn", re.compile(r"[\u0C80-\u0CFF]")),
    "ml-IN": ("Malayalam", "ml", re.compile(r"[\u0D00-\u0D7F]")),
    "mr-IN": ("Marathi", "mr", re.compile(r"[\u0900-\u097F]")),
    "bn-IN": ("Bengali", "bn", re.compile(r"[\u0980-\u09FF]")),
    "gu-IN": ("Gujarati", "gu", re.compile(r"[\u0A80-\u0AFF]")),
    "pa-IN": ("Punjabi", "pa", re.compile(r"[\u0A00-\u0A7F]")),
    "od-IN": ("Odia", "or", re.compile(r"[\u0B00-\u0B7F]")),
}

# Fixed English paragraphs. Keep free of colons, which made Sarvam Translate return English unchanged, and keep the
# sentences short: long ones came back with parts moved or missing.
PARAGRAPHS = {
    "head": "To lender {1}, about gold loan {2}.",
    "take_jewel": (
        "We want to pledge {1} as extra gold for our loan of {2}. "
        "Please confirm that you will accept it within {3} working days of testing it. "
        "Please also tell us what value you will give it under your {4} limit."
    ),
    "amount_due": (
        "If we pay {1} today, our loan of {2} will be within your {3} limit. Please confirm this. "
        "Please also confirm that nothing else is due now."
    ),
    "part_release": (
        "Please release {1} and keep our loan of {2} open. The release fee is {3}. "
        "You will return the gold within {4} working days. Please confirm these terms."
    ),
    "closing": (
        "We want to close this loan today. Please confirm that {1} is the full amount, with all charges included. "
        "Please also confirm that you will return all our gold within {2} working days of payment."
    ),
    "combine": (
        "Please combine our gold loans into one loan of {1}, within your {2} limit. The combining fee is {3}. "
        "This will be done within {4} working days of testing the gold. Please confirm these terms."
    ),
    "more_time": (
        "Our loan of {1} is over its limit by {2}. We have {3} working days left to pay. "
        "Please give us more time to arrange this amount. Please do not auction our gold until then."
    ),
    "condition": (
        "You told us that your yes depends on the condition “{1}”. "
        "Please tell us in writing whether this condition has been met."
    ),
    "sign": "Please reply in writing before we pay or move any gold. Thank you, {1}.",
}

# The same paragraphs in Tamil, one sentence for each English one. Change both together, and ask Aakash to read the Tamil.
TAMIL = {
    "head": "கடன் வழங்குநர் {1} அவர்களுக்கு, தங்கக் கடன் {2} பற்றி.",
    "take_jewel": (
        "எங்கள் {2} கடனுக்குக் கூடுதல் தங்கமாக {1} அடகு வைக்க விரும்புகிறோம். "
        "அதைப் பரிசோதித்த {3} வேலை நாட்களுக்குள் ஏற்றுக்கொள்வீர்கள் என்பதை உறுதிப்படுத்தவும். "
        "உங்கள் {4} வரம்பின்படி அதற்கு எவ்வளவு மதிப்பு தருவீர்கள் என்பதையும் தெரிவிக்கவும்."
    ),
    "amount_due": (
        "இன்று {1} செலுத்தினால், எங்கள் {2} கடன் உங்கள் {3} வரம்பிற்குள் வரும். இதை உறுதிப்படுத்தவும். "
        "இப்போது வேறு எந்தத் தொகையும் செலுத்த வேண்டியதில்லை என்பதையும் உறுதிப்படுத்தவும்."
    ),
    "part_release": (
        "{1}-ஐ விடுவித்து, எங்கள் {2} கடனைத் தொடரவும். விடுவிப்புக் கட்டணம் {3}. "
        "{4} வேலை நாட்களுக்குள் தங்கத்தைத் திருப்பித் தருவீர்கள். இந்த விதிமுறைகளை உறுதிப்படுத்தவும்."
    ),
    "closing": (
        "இந்தக் கடனை இன்று முடிக்க விரும்புகிறோம். "
        "எல்லாக் கட்டணங்களும் சேர்த்து முழுத் தொகை {1} என்பதை உறுதிப்படுத்தவும். "
        "பணம் செலுத்திய {2} வேலை நாட்களுக்குள் எங்கள் தங்கம் முழுவதையும் திருப்பித் தருவீர்கள் என்பதையும் உறுதிப்படுத்தவும்."
    ),
    "combine": (
        "எங்கள் தங்கக் கடன்களை, உங்கள் {2} வரம்பிற்குள், {1} கொண்ட ஒரே கடனாக இணைக்கவும். இணைப்புக் கட்டணம் {3}. "
        "தங்கத்தைப் பரிசோதித்த {4} வேலை நாட்களுக்குள் இது முடியும். இந்த விதிமுறைகளை உறுதிப்படுத்தவும்."
    ),
    "more_time": (
        "எங்கள் {1} கடன் அதன் வரம்பைவிட {2} அதிகமாக உள்ளது. செலுத்த இன்னும் {3} வேலை நாட்கள் உள்ளன. "
        "இந்தத் தொகையை ஏற்பாடு செய்ய எங்களுக்குக் கூடுதல் அவகாசம் கொடுங்கள். அதுவரை எங்கள் தங்கத்தை ஏலம் விட வேண்டாம்."
    ),
    "condition": (
        "இந்த ஒப்புதலுக்கு “{1}” என்ற நிபந்தனை இருப்பதாக நீங்கள் தெரிவித்தீர்கள். "
        "அந்த நிபந்தனை நிறைவேறியுள்ளதா என்பதை எழுத்துப்பூர்வமாகத் தெரிவிக்கவும்."
    ),
    "sign": "நாங்கள் பணம் செலுத்துவதற்கோ தங்கத்தை மாற்றுவதற்கோ முன்பு எழுத்துப்பூர்வமாகப் பதிலளிக்கவும். நன்றி, {1}.",
}

# Mistakes found by reading what Sarvam Translate returned: units it guessed for a blank, "promise" for "pledge", a
# lost limit or working day, "release" as from prison. {(language, paragraph): [(its words, ours)]}. No native speaker has checked these.
CORRECTIONS = {
    ("hi-IN", "take_jewel"): [
        ("{1} अतिरिक्त सोने का वादा करना चाहते हैं", "{1} अतिरिक्त सोने के रूप में गिरवी रखना चाहते हैं"),
        ("स्वीकार कर लेंगी", "स्वीकार कर लेंगे"), ("क्या मूल्य देंगी", "क्या मूल्य देंगे")],
    ("hi-IN", "part_release"): [
        ("{1} को रिहा करें", "{1} को गिरवी से मुक्त करें"),
        ("रिहाई शुल्क", "छुड़ाने का शुल्क"),
        ("वापस कर देंगी", "वापस कर देंगे")],
    ("hi-IN", "closing"): [("वापस कर देंगी", "वापस कर देंगे")],
    ("hi-IN", "more_time"): [("हमारे {1} का ऋण {2} से अपनी सीमा से अधिक है", "हमारा {1} का ऋण अपनी सीमा से {2} अधिक है")],
    ("hi-IN", "sign"): [("कृपया भुगतान करने", "कृपया हमारे भुगतान करने")],
    ("te-IN", "take_jewel"): [("మేము {2} రుణం కోసం {1} అదనపు బంగారాన్ని", "మేము మా {2} రుణానికి {1}ని అదనపు బంగారంగా")],
    ("te-IN", "closing"): [("మీరు చెల్లించిన", "మేము చెల్లించిన")],
    ("te-IN", "more_time"): [("{2} దాటిపోయింది", "{2} మేర దాటిపోయింది")],
    ("kn-IN", "take_jewel"): [("ಹೆಚ್ಚುವರಿ ಚಿನ್ನವಾಗಿ ನೀಡಲು", "ಹೆಚ್ಚುವರಿ ಚಿನ್ನವಾಗಿ ಅಡವಿಡಲು")],
    ("kn-IN", "amount_due"): [("ಬೇರೆ ಏನೂ", "ಈಗ ಬೇರೆ ಏನೂ")],
    ("kn-IN", "more_time"): [("ಸಾಲದ ಮಿತಿ {2} ಮೀರಿದೆ", "ಸಾಲವು ಅದರ ಮಿತಿಯನ್ನು {2} ರಷ್ಟು ಮೀರಿದೆ")],
    ("ml-IN", "take_jewel"): [("{1} രൂപ അധിക സ്വർണ്ണം", "{1} അധിക സ്വർണ്ണമായി")],
    ("ml-IN", "part_release"): [("സ്വർണം തിരികെ നൽകും", "നിങ്ങൾ സ്വർണം തിരികെ നൽകും")],
    ("ml-IN", "closing"): [("തിരികെ നൽകുമെന്ന് ഉറപ്പാക്കുക", "നിങ്ങൾ തിരികെ നൽകുമെന്ന് ദയവായി സ്ഥിരീകരിക്കുക")],
    ("mr-IN", "take_jewel"): [
        ("{1} अतिरिक्त सोने देण्याची प्रतिज्ञा करू इच्छितो", "{1} अतिरिक्त सोने म्हणून तारण ठेवू इच्छितो"),
        ("{3} दिवसांच्या", "{3} कार्यालयीन दिवसांच्या"), ("खात्री करा", "पुष्टी करा")],
    ("mr-IN", "amount_due"): [
        ("जर आपण आज {1} पैसे भरले, तर आपले {2} चे कर्ज आपल्या", "जर आम्ही आज {1} भरले, तर आमचे {2} चे कर्ज तुमच्या"),
        ("निश्चित करा", "पुष्टी करा")],
    ("mr-IN", "closing"): [("खात्री करा", "पुष्टी करा"), ("निश्चित करा", "पुष्टी करा")],
    ("mr-IN", "more_time"): [("आपले {1}", "आमचे {1}"), ("आपल्याकडे {3} दिवस", "आमच्याकडे {3} कार्यालयीन दिवस")],
    ("bn-IN", "take_jewel"): [("{1} অতিরিক্ত সোনা দিতে চাই", "{1} অতিরিক্ত সোনা হিসেবে বন্ধক রাখতে চাই")],
    ("bn-IN", "amount_due"): [("{3} টাকার সীমার", "{3} সীমার")],
    ("bn-IN", "part_release"): [("{1} কে মুক্তি দিন", "{1} বন্ধক থেকে মুক্ত করুন"), ("মুক্তির ফি", "ছাড়ানোর ফি")],
    ("bn-IN", "more_time"): [("ঋণ {2} এর বেশি", "ঋণ তার সীমার চেয়ে {2} বেশি")],
    ("gu-IN", "take_jewel"): [
        ("{1} વધારાના સોનાનું વચન આપવા", "{1} વધારાના સોના તરીકે ગીરવે મૂકવા"), ("ખાતરી કરો", "પુષ્ટિ કરો")],
    ("gu-IN", "amount_due"): [("જો આપણે", "જો અમે"), ("તો આપણી", "તો અમારી")],
    ("gu-IN", "closing"): [("કૃપા કરીને ખાતરી કરો", "કૃપા કરીને પુષ્ટિ કરો"), ("એ પણ ખાતરી કરો", "એ પણ પુષ્ટિ કરો")],
    ("pa-IN", "head"): [("ਦੇਣ ਵਾਲੀ", "ਦੇਣ ਵਾਲੇ")],
    ("pa-IN", "part_release"): [("{1} ਨੂੰ ਰਿਹਾਅ ਕਰੋ", "{1} ਨੂੰ ਰਿਲੀਜ਼ ਕਰੋ")],
    ("pa-IN", "more_time"): [("{2} ਨਾਲ ਆਪਣੀ ਸੀਮਾ ਤੋਂ ਵੱਧ", "ਆਪਣੀ ਸੀਮਾ ਤੋਂ {2} ਵੱਧ")],
    ("od-IN", "take_jewel"): [("{1} ଅତିରିକ୍ତ ସୁନା ଦେବାକୁ ପ୍ରତିଜ୍ଞା କରୁଛୁ", "{1} ଅତିରିକ୍ତ ସୁନା ଭାବରେ ବନ୍ଧକ ରଖିବାକୁ ଚାହୁଁଛୁ")],
    ("od-IN", "amount_due"): [("{1} ପଇସା ଦେଉ", "{1} ଦେଉ"), ("{3} ଟଙ୍କା ସୀମା", "{3} ସୀମା")],
    ("od-IN", "closing"): [("ଆପଣ ପୈଠ କରିବାର {2} କାର୍ଯ୍ୟ ଦିବସ ମଧ୍ୟରେ ଆମର", "ଆମେ ପୈଠ କରିବାର {2} କାର୍ଯ୍ୟ ଦିବସ ମଧ୍ୟରେ ଆପଣ ଆମର")],
    ("hi-IN", "condition"): [("आपकी हाँ शर्त \"{1}\" पर", "आपकी सहमति \"{1}\" शर्त पर")],
    ("te-IN", "condition"): [("మీ అవును", "మీ అంగీకారం")],
    ("mr-IN", "condition"): [("तुमची होकार", "तुमचा होकार")],
    ("bn-IN", "condition"): [("আপনার হ্যাঁ", "আপনার সম্মতি")],
    ("gu-IN", "condition"): [("તમારી હા \" {1} \"", "તમારી સંમતિ \"{1}\"")],
    ("pa-IN", "condition"): [("ਤੁਹਾਡੀ ਹਾਂ ਸ਼ਰਤ \"{1}\"", "ਤੁਹਾਡੀ ਸਹਿਮਤੀ \"{1}\" ਸ਼ਰਤ")],
    ("od-IN", "condition"): [("ତୁମେ ଆମକୁ କହିଥିଲ ଯେ ତୁମର ହଁ", "ଆପଣ ଆମକୁ କହିଥିଲେ ଯେ ଆପଣଙ୍କ ସମ୍ମତି"), ("ଭାବରେ କୁହ", "ଭାବରେ ଜଣାନ୍ତୁ")],
    ("od-IN", "combine"): [
        ("ଆମର ସମସ୍ତ ସୁନା ଋଣକୁ", "ଆମର ସୁନା ଋଣଗୁଡ଼ିକୁ"), ("{2} ଟଙ୍କା ସୀମା", "{2} ସୀମା"), ("{3} ଟଙ୍କା", "{3}")],
}

TITLES = {
    "take_jewel": "Take the extra jewel",
    "amount_due": "Exact amount due",
    "part_release": "Part-release terms",
    "closing": "Closing amount",
    "combine": "Combining offer",
    "more_time": "Ask for more time",
}


def check_paragraph(english: str, translated: str, target: str) -> bool:
    """True only when translated text is in the target script and keeps every {n} blank untouched."""
    if target not in LANGUAGES or not isinstance(translated, str):
        return False
    if translated.strip() == english.strip():
        return False
    if Counter(BLANK.findall(english)) != Counter(BLANK.findall(translated)):
        return False
    stripped = BLANK.sub("", translated)
    if "{" in stripped or "}" in stripped:
        return False
    return bool(LANGUAGES[target][2].search(translated)) and not re.search(r"[A-Za-z]{2}", stripped)  # no English left in it


def _fill(template: str, values: list[str]) -> str:
    return BLANK.sub(lambda m: values[int(m.group()[1:-1]) - 1], template)


def _display_jewel(name: str) -> str:
    return re.sub(r"([^\d\s])(\d+)$", r"\1 \2", name.strip())


def _join_names(names: list[str], *, english: bool = True) -> str:
    shown = [_display_jewel(n) for n in names]
    if not shown:
        return "the extra jewel"
    if len(shown) == 1:
        return shown[0]
    if not english:
        return ", ".join(shown)
    return ", ".join(shown[:-1]) + " and " + shown[-1]


def _translated(client, key: str, language: str) -> str:
    """A paragraph in another language, from disk only: a visitor's letter never calls Sarvam."""
    if language == "ta-IN":
        return TAMIL[key]
    if client is None:
        raise NotRecorded("no recordings directory")
    text = Sarvam(client.dir, mode="replay").translate(PARAGRAPHS[key], target=language)
    for wrong, right in CORRECTIONS.get((language, key), []):
        text = text.replace(wrong, right)
    return text


def _is_ready(client, language: str) -> bool:
    try:
        return all(check_paragraph(english, _translated(client, key, language), language) for key, english in PARAGRAPHS.items())
    except Exception:  # noqa: BLE001 - a missing or unreadable saved paragraph hides the language
        return False


def available_languages(client) -> list[dict[str, str]]:
    """Languages whose full set of fixed paragraphs is ready locally (Tamil always first)."""
    return [{"code": code, "name": name} for code, (name, _, _) in LANGUAGES.items() if _is_ready(client, code)]


def _grouped_needs(rescue) -> list[tuple[str, list[str]]]:
    p = rescue.best_plan()
    needed = sorted(needs(p, rescue.loans))
    order: list[str] = []
    by_loan: dict[str, list[str]] = {}
    for what, loan in needed:
        if loan not in by_loan:
            order.append(loan)
            by_loan[loan] = []
        by_loan[loan].append(what)
    return [(loan, by_loan[loan]) for loan in order]


def _body_keys(topics: list[str]) -> list[str]:
    keys: list[str] = []
    if any(t == "written refinance offer" for t in topics):
        keys.append("combine")
    if any(t == "payoff quote" for t in topics):
        keys.append("closing")
    elif any(t == "part-release terms" for t in topics):
        keys.append("part_release")
    if any(t == "exact amount due" for t in topics):
        keys.append("amount_due")
    if any(t.startswith("accept ") for t in topics):
        keys.append("take_jewel")
    return keys


def _title_for(keys: list[str]) -> str:
    return " and ".join(TITLES[k] for k in keys if k in TITLES) or "Written confirmation"


def _values_for(key: str, rescue, loan: str, topics: list[str], *, english: bool = True) -> list[str]:
    p = rescue.best_plan()
    info = rescue.loans[loan]
    joined = p.get("join")
    whole = joined if joined and joined["to"] == loan else None
    limit = f"{min(info['limit'], band(whole['new_loan'])) if whole else info['limit']}%"  # a bigger loan can have a lower limit
    if key == "head":
        return ["[Lender name]", "[Loan number]"]
    if key == "sign":
        return ["[Borrower name]"]
    if key == "combine":
        fee = rupees(joined["fee"]) if (loan, "join_fee") in rescue.known else "[combining fee]"
        return [rupees(joined["new_loan"]), limit, fee, str(info["intake_days"])]
    if key == "closing":
        return [rupees(info["payoff"]), str(info["release_days"])]
    if key == "part_release":
        moved_out = [n for n, src, _ in p["moves"] if src == loan]
        fee = rupees(info["release_fee"]) if (loan, "release_fee") in rescue.known else "[release fee]"
        days = str(info["release_days"]) if (loan, "release_days") in rescue.known else "[working days]"
        return [_join_names(moved_out, english=english), rupees(info["owed"]), fee, days]
    if key == "amount_due":
        return [rupees(p["pay"][loan]), rupees(whole["new_loan"] if whole else info["owed"]), limit]
    if key == "take_jewel":
        moved_in = [n for n, _, to in p["moves"] if to == loan]
        names = moved_in or [t[7:] for t in topics if t.startswith("accept ")]
        return [_join_names(names, english=english), rupees(info["owed"]), str(info["intake_days"]), limit]
    if key == "more_time":
        short = max(0, -family_cover({loan: info}))
        return [rupees(info["owed"]), rupees(short), str(info["deadline"])]
    raise KeyError(key)


def letters_for(call) -> list[dict]:
    """Ordered list of letters available when a call has finished."""
    if call.phase != "done":
        return []
    rescue = call.rescue
    out = []
    seen: set[str] = set()
    for loan, topics in _grouped_needs(rescue):
        seen.add(loan)
        confirmed = all((w, loan) in rescue.written for w in topics)
        next_topic = call.now[2] if call.now[:2] == ("get_written", loan) else None
        keys = _body_keys(topics)
        out.append({
            "loan": loan,
            "kind": "plan",
            "title": _title_for(keys),
            "confirmed": confirmed,
            "next_topic": next_topic,
            "asks": call.paper(loan, next_topic) if next_topic else None,
            "quoted": call.quoted.get(loan),
        })
    for loan in rescue.best_plan()["unfixed"]:
        if loan not in seen:
            out.append({
                "loan": loan,
                "kind": "more_time",
                "title": TITLES["more_time"],
                "confirmed": loan in call.extended,
                "next_topic": "more time" if call.own else None,  # it can be extended twice
                "asks": call.paper(loan, "more time") if call.own else None,
                "quoted": None,
            })
    return out


def draft_letter(client, rescue, loan: str, language: str = "ta-IN", conditions: dict | None = None) -> dict:
    """Build English and translated confirmation letter text for one lender. conditions: {(loan, question): its words, or None if unknown}."""
    p = rescue.best_plan()
    grouped = dict(_grouped_needs(rescue))
    if loan in grouped:
        topics = grouped[loan]
        body_keys = _body_keys(topics)
        kind = "plan"
        title = _title_for(body_keys)
    elif loan in p["unfixed"]:
        topics = []
        body_keys = ["more_time"]
        kind = "more_time"
        title = TITLES["more_time"]
    else:
        raise KeyError(loan)
    # the sentence around the quoted words has its own full stop
    hangs = {key: re.sub(r"[\s.,;:!?।…]+$", "", conditions[loan, PART_OF[key]] or "").strip() or UNKNOWN for key in body_keys if (loan, PART_OF.get(key)) in (conditions or {})}
    keys = [("head", None)]
    for key in body_keys:
        keys += [(key, None)] + ([("condition", hangs[key])] if key in hangs else [])
    keys += [("sign", None)]

    english_parts = []
    translated_parts: list[str] | None = [] if language in LANGUAGES else None
    for key, words in keys:
        en_para = PARAGRAPHS[key]
        en_values = [words] if words else _values_for(key, rescue, loan, topics, english=True)
        # said here, because changing the paragraph itself would lose its bought translations
        english_parts.append(re.sub(r"\b1 working days\b", "1 working day", _fill(en_para, en_values)))
        if translated_parts is not None:
            try:
                tr_para = _translated(client, key, language)
            except Exception:  # noqa: BLE001 - fall back to English only on any translation failure
                translated_parts = None
                continue
            if not check_paragraph(en_para, tr_para, language):
                translated_parts = None
                continue
            tr_values = [words] if words else _values_for(key, rescue, loan, topics, english=False)
            translated_parts.append(_fill(tr_para, tr_values))

    lang_name, html_lang = (LANGUAGES[language][0], LANGUAGES[language][1]) if language in LANGUAGES else ("English", "en")
    english_only = translated_parts is None
    return {
        "loan": loan,
        "kind": kind,
        "title": title,
        "language": language,
        "lang": "en" if english_only else html_lang,
        "language_name": "English" if english_only else lang_name,
        "english": "\n\n".join(english_parts),
        "translated": None if english_only else "\n\n".join(translated_parts),
        "english_only": english_only,
    }
