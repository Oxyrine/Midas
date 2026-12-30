"""What Midas says. Fixed sentences with the amounts filled in by code; no AI and no network here."""
import json
import re
from pathlib import Path

from engine.session import TENS, UNITS

SMALL = {n: w for w, n in (UNITS | TENS).items()}

ASK = {  # to a lender: spoken Hindi in Roman letters, amounts in English number words
    "joins": "Kya aap uske {all} gold loans ek loan mein combine kar sakte hain?",
    "takes": "Kya aap is loan mein ek extra {jewel} lenge?",
    "frees": "Loan close kiye bina ek {jewel} release ho sakta hai?",
    "again": "Kya is scheme mein part-release allowed hai? Ek {jewel} {value} ka hai, aur loan {owed} ka.",
    "payoff": "Aaj loan close karne ke liye total kitna dena hoga?",
    "release_fee": "Ek {jewel} release karne ki fee kitni hai?",
    "join_fee": "Loans combine karne ki fee kitni hai?",
    "release_days": "Gold kitne din mein milega?",
    "read_back": "{words}. {digits}. Sahi hai?",
    "no_fee": "Koi fee nahi. Sahi hai?",
    "hello": "Namaste. Main Midas hoon, ek AI assistant. Meena ji line par hain, "
             "aur main unke gold loan ke baare mein kuch sawaal poochunga."}  # no question: "haan, boliye" must not sound like a yes

ASK_ENGLISH = {  # what each of those lines means, shown under it and never spoken
    "joins": "Can you combine {all} of her gold loans into one?",
    "takes": "Will you take one extra {jewel} into this loan?",
    "frees": "Can one {jewel} be released without closing the loan?",
    "again": "Is part-release allowed in this scheme? One {jewel} is worth {value}, and the loan is {owed}.",
    "payoff": "How much in total would close the loan today?",
    "release_fee": "What is the fee to release one {jewel}?",
    "join_fee": "What is the fee to combine the loans?",
    "release_days": "In how many days will the gold come back?",
    "read_back": "{amount}. Is that right?",
    "no_fee": "No fee. Is that right?",
    "hello": "Hello. I am Midas, an AI assistant. Meena is on the line, and I will ask some questions about her gold loan."}

# When the loans are the visitor's own, they put the question to their lender themselves, or play it aloud, so it says "our".
OWN = {
    "hi-IN": ASK | {
        "joins": "Kya aap hamare {all} gold loans ek loan mein combine kar sakte hain?",
        "hello": "Namaste. Main Midas hoon, ek AI assistant. Main is family ke gold loan ke baare mein kuch sawaal poochunga."},
    "ta-IN": {
        "joins": "எங்க {all} நகைக் கடனையும் ஒரே கடனா மாத்த முடியுமா?",
        "takes": "இந்தக் கடனுக்குக் கூடுதலா ஒரு {jewel} அடமானமா எடுத்துப்பீங்களா?",
        "frees": "கடனை முடிக்காம ஒரு {jewel} மட்டும் திருப்பித் தர முடியுமா?",
        "again": "இந்தக் கடன்ல ஒரு நகையை மட்டும் திருப்பித் தர முடியுமா? ஒரு {jewel_plain} மதிப்பு {value}, கடன் {owed}.",
        "payoff": "இன்னைக்குக் கடனை முழுசா முடிக்க மொத்தம் எவ்வளவு கட்டணும்?",
        "release_fee": "ஒரு {jewel} திருப்பித் தர கட்டணம் எவ்வளவு?",
        "join_fee": "எல்லாக் கடனையும் ஒண்ணா சேர்க்க கட்டணம் எவ்வளவு?",
        "release_days": "நகை எத்தனை நாள்ல திரும்பக் கிடைக்கும்?",
        "hello": "வணக்கம். நான் மைதாஸ், ஒரு AI உதவியாளர். இந்தக் குடும்பத்தோட நகைக் கடன் பத்திச் சில கேள்விகள் கேட்கிறேன்."}}

OWN_ENGLISH = ASK_ENGLISH | {
    "joins": "Can you combine {all} of our gold loans into one?",
    "hello": "Hello. I am Midas, an AI assistant. I will ask some questions about this family's gold loan."}

ASIDE = {  # to a lender whose reply was not an answer. The question comes again right after
    "who": "Main Midas hoon, ek AI assistant. Meena ji line par hain.",
    "repeat": "Ji, main phir se poochta hoon.",
    "details": "Is loan par {owed} baaki hai.",
    "details_jewel": "{jewel} {value} ka hai, aur is loan par {owed} baaki hai.",
    "details_joins": "Unke loans {owed} ke hain.",
    "why": "Meena ji apna gold bachana chahti hain, isliye pooch raha hoon.",
    "why_frees": "Part-release matlab, loan chalta rahe aur ek jewel wapas mil jaye.",
    "wait": "Ji, main line par hoon.",
    "pay": "Is call par koi payment ya OTP nahi milega.",
    "other": "Maaf kijiye, main sirf is gold loan ke baare mein baat kar sakta hoon.",
    "sure": "Haan ya na mein bata dijiye.",
    "number": "Koi baat nahi, par mujhe exact number chahiye.",
    "sorry": "Maaf kijiye, phir se bataiye."}

ASIDE_ENGLISH = {
    "who": "I am Midas, an AI assistant. Meena is on the line.",
    "repeat": "Of course, I will ask again.",
    "details": "{owed} is owed on this loan.",
    "details_jewel": "The {jewel} is worth {value}, and {owed} is owed on this loan.",
    "details_joins": "Her loans are {owed}.",
    "why": "Meena wants to keep her gold, so I am asking.",
    "why_frees": "Part-release means the loan carries on and one jewel comes back.",
    "wait": "Sure, I am on the line.",
    "pay": "There will be no payment or OTP on this call.",
    "other": "Sorry, I can only talk about this gold loan.",
    "sure": "Please tell me yes or no.",
    "number": "No problem, but I need the exact number.",
    "sorry": "Sorry, please tell me again."}

TAMIL = {  # to Meena. A wrong word here could mislead her, so these are never written by AI. {lender} is a jewel: see loan_names()
    "must_check_payoff": "{lender} கடன் கொடுத்தவங்ககிட்ட பேசினேன். முழு கடனையும் முடிக்க {payoff} கட்டணும்னு சொல்றாங்க. "
                         "ஒரு {jewel_obj} மட்டும் திருப்பித் தர, மேனேஜர்கிட்ட கேட்கணுமாம். கேட்கச் சொல்லட்டுமா?",
    "must_check": "{lender} கடன் கொடுத்தவங்க மேனேஜர்கிட்ட கேட்கணுமாம். கேட்கச் சொல்லட்டுமா?",
    "unclear": "{lender} கடன் கொடுத்தவங்க தெளிவா பதில் சொல்லல. அடுத்த கேள்வியைக் கேட்கலாமா?",
    "refused": "{lender} கடன் கொடுத்தவங்க கூடுதல் நகை வாங்க மாட்டேன்னு சொல்லிட்டாங்க.",
    "still_open": "{lender} கடன் கொடுத்தவங்களோட மேனேஜர் என்ன சொன்னார்னு இன்னும் தெரியல. திரும்பக் கேட்கட்டுமா?",
    "new_plan": "{lender} கடன் கொடுத்தவங்க ஒரு {jewel_obj}த் திருப்பித் தர ஒத்துக்கிட்டாங்க. அதுக்குக் கட்டணம் {fee}. "
                "கடன் கொடுத்தவங்க எழுத்துல உறுதி பண்ணினா, எல்லாம் சேர்த்து இப்போ {cash} கட்டினா போதும்.",
    "enough": "கடன் கொடுத்தவங்க எழுத்துல உறுதி பண்ணினா, இப்போ மொத்தம் {cash} போதும்.",
    "nothing": "கடன் கொடுத்தவங்க எழுத்துல உறுதி பண்ணினா, இப்போ எதுவும் கட்ட வேண்டாம்.",
    "enough_written": "இப்போ மொத்தம் {cash} போதும்.",  # once every paper is in
    "nothing_written": "இப்போ எதுவும் கட்ட வேண்டாம்.",
    "partly": "எல்லா கடனையும் இப்போ சரி பண்ண முடியாது. கடன் கொடுத்தவங்க எழுத்துல உறுதி பண்ணினா, {cash} கட்டி {jewel_obj}க் காப்பாத்தலாம். "
              "மத்த கடனுக்கு இன்னும் கொஞ்சம் நேரம் கேட்கலாம்.",
    "too_little": "இப்போ இருக்கிற பணத்துல சரி பண்ண முடியாது. நேரம் கேட்கலாம்.",
    "so_far": "இதுவரைக்கும் கணக்கு {cash}. {lender} கடன் கொடுத்தவங்க சொல்ல வேண்டிய விவரம் இன்னும் வரல.",
    "no_answer_yet": "{lender} கடன் கொடுத்தவங்க இன்னும் பதில் சொல்லல.",
    # when her reply is neither yes nor no. What she was asked comes again right after
    "explain": "மறுபடியும் சொல்றேன்.",
    "wait": "அவசரம் இல்ல, யோசிச்சுச் சொல்லுங்க.",
    "worry": "புரியுது. உங்க நகையைக் காப்பாத்தத்தான் முயற்சி பண்றேன்.",
    "other": "இந்த நகைக் கடன் பத்தி மட்டும்தான் என்னால பேச முடியும்.",
    "right_number": "{lender} கடன் கொடுத்தவங்க இந்த விவரத்தைச் சொன்னாங்க. இது சரியா?"}

ENGLISH = {  # what each Tamil line means, shown under it and never spoken
    "must_check_payoff": "I spoke to the {lender} lender. They say closing the whole loan costs {payoff}. "
                         "To give back just one {jewel}, they must ask their manager. Shall I tell them to ask?",
    "must_check": "The {lender} lender must ask a manager. Shall I tell them to ask?",
    "unclear": "The {lender} lender did not give a clear answer. Shall I ask the next question?",
    "refused": "The {lender} lender said they will not take extra jewellery.",
    "still_open": "We still don't know what the {lender} lender's manager said. Shall I ask again?",
    "new_plan": "The {lender} lender agreed to give back one {jewel}. The fee for that is {fee}. "
                "If the lenders confirm it in writing, {cash} in total is enough now.",
    "enough": "If the lenders confirm it in writing, {cash} in total is enough now.",
    "nothing": "If the lenders confirm it in writing, there is nothing to pay now.",
    "enough_written": "{cash} in total is now enough.",
    "nothing_written": "There is nothing to pay now.",
    "partly": "We can't fix every loan now. If the lenders confirm it in writing, paying {cash} can save the {jewel}. We can ask for a little more time on the rest.",
    "too_little": "The cash there is now cannot fix this. We can ask for time.",
    "so_far": "The sum so far is {cash}. The {lender} lender still has to give one detail.",
    "no_answer_yet": "The {lender} lender has not answered yet.",
    "explain": "I will say it again.",
    "wait": "There is no hurry. Think it over and tell me.",
    "worry": "I understand. I am trying to save your gold.",
    "other": "I can only talk about this gold loan.",
    "right_number": "The {lender} lender gave this number. Is it right?"}

LOANS = {"bangle": "வளையல்", "necklace": "நெக்லஸ்", "chain": "செயின்", "ring": "மோதிரக்", "earring": "கம்மல்"}  # before "கடன்"
NAMES = LOANS | {"ring": "மோதிரம்", "jewel": "நகை"}  # the word on its own
PLACES = [("first", "முதல்"), ("second", "ரெண்டாவது"), ("third", "மூணாவது")]

JEWELS = {  # the Tamil word as the object of a sentence
    "bangle": "வளையலை", "necklace": "நெக்லஸை", "chain": "செயினை", "ring": "மோதிரத்தை", "earring": "கம்மலை", "jewel": "நகையை"}


# The other languages: one file each, so that somebody who speaks one can correct it. Unlike the Tamil above, no speaker has read them yet.
FILES = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted((Path(__file__).parent.parent / "data/languages").glob("*.json"))}
OWN |= {"en-IN": OWN_ENGLISH} | {code: f["ask"] for code, f in FILES.items() if "ask" in f}
TELL = {"ta-IN": TAMIL, "en-IN": ENGLISH} | {code: f["tell"] for code, f in FILES.items() if "tell" in f}  # to the family
_NAMES = {code: f["names"] for code, f in FILES.items() if "names" in f}
OBJECTS = {"ta-IN": JEWELS, "en-IN": {}} | {code: {k: words[1] for k, words in n["jewels"].items()} for code, n in _NAMES.items()}
PLAIN = {"ta-IN": NAMES, "en-IN": {}} | {code: {k: words[0] for k, words in n["jewels"].items()} for code, n in _NAMES.items()}
ALL = {"ta-IN": ("ரெண்டு", "மூணு"), "en-IN": ("all", "all three")} | {code: n["all"] for code, n in _NAMES.items()}  # of two loans, of three
RUPEES = {"ta-IN": "ரூபாய்"} | {code: n["rupees"] for code, n in _NAMES.items() if code != "hi-IN"}


def rupees(n):
    """₹1,50,000: the last three digits, then pairs."""
    head, tail = str(abs(n))[:-3], str(abs(n))[-3:]
    head = re.sub(r"(?<=\d)(?=(\d\d)+$)", ",", head)
    return ("−" if n < 0 else "") + "₹" + (head + "," if head else "") + tail


def spoken(text, language):
    """The same line, written so that Bulbul reads it aloud properly. Checked against real speech in docs/first-calls.md."""
    word = RUPEES.get(language, "rupees")  # it ends "₹20,400" in the English word, even in Tamil
    text = re.sub(r"₹(\d+(?:,\d+)*)", rf"\1 {word}", text)
    return re.sub(r"\bHaan\b", "हाँ", text) if language == "hi-IN" else text  # in Roman letters it is spelled out, H-A-N


def amount_words(n):
    """English number words, the way Hindi and Tamil speakers say amounts: lakh, thousand, hundred."""
    if n < 21 or (n < 100 and n % 10 == 0):
        return SMALL[n]
    for size, word in ((100_000, "lakh"), (1_000, "thousand"), (100, "hundred"), (10, "")):
        if n >= size:
            head = amount_words(n // size) + " " + word if word else SMALL[n // 10 * 10]
            return head.strip() + (" " + amount_words(n % size) if n % size else "")


def digit_words(n):
    return ", ".join(SMALL[int(d)] for d in str(n))


def plain(name):
    """bangle2 -> bangle, ring (B) -> ring."""
    return re.sub(r"\s*(\(\w+\)|\d+)$", "", re.sub(r"\s*\(\w+\)$", "", name)).strip()


def jewel(name):
    """The word Midas may say aloud. A name someone typed in is never spoken."""
    word = plain(name).lower()
    return word if word in JEWELS else "jewel"


def loan_names(loans, language="ta-IN"):
    """{id: (English, the visitor's language)}: what people call each loan. The jewel it holds, or its place when that would not tell them apart."""
    kinds = {i: {jewel(n) for n in l["items"]} for i, l in loans.items()}
    seen = [k for held in kinds.values() for k in held]
    if len(seen) == len(set(seen)) == len(loans) and "jewel" not in seen:
        words = LOANS if language == "ta-IN" else PLAIN[language]
        return {i: (kind, words.get(kind, kind)) for i, (kind,) in kinds.items()}
    if language == "ta-IN":
        return dict(zip(loans, PLACES))
    places = [english for english, _ in PLACES]
    return dict(zip(loans, zip(places, _NAMES[language]["places"] if language in _NAMES else places)))


def read_back(n):
    """(what Midas says, what it means)"""
    if not n:
        return ASK["no_fee"], ASK_ENGLISH["no_fee"]
    return (ASK["read_back"].format(words=amount_words(n).capitalize(), digits=digit_words(n).capitalize()),
            ASK_ENGLISH["read_back"].format(amount=rupees(n)))
