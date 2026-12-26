"""What Midas says. Fixed sentences with the amounts filled in by code; no AI and no network here."""
import re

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

TAMIL = {  # to Meena. A wrong word here could mislead her, so these are never written by AI
    "must_check_payoff": "லெண்டர் {lender} கிட்ட பேசினேன். முழு கடனையும் முடிக்க {payoff} கட்டணும்னு சொல்றாங்க. "
                         "ஒரு {jewel_obj} மட்டும் திருப்பித் தர, மேனேஜர்கிட்ட கேட்கணுமாம். கேட்கச் சொல்லட்டுமா?",
    "must_check": "{lender} மேனேஜர்கிட்ட கேட்கணுமாம். கேட்கச் சொல்லட்டுமா?",
    "unclear": "{lender} தெளிவா பதில் சொல்லல. அடுத்த கேள்வியைக் கேட்கலாமா?",
    "refused": "லெண்டர் {lender} கூடுதல் நகை வாங்க மாட்டேன்னு சொல்லிட்டாங்க.",
    "still_open": "லெண்டர் {lender}-யோட மேனேஜர் என்ன சொன்னார்னு இன்னும் தெரியல. திரும்பக் கேட்கட்டுமா?",
    "new_plan": "லெண்டர் {lender} ஒரு {jewel_obj}த் திருப்பித் தர ஒத்துக்கிட்டாங்க. அதுக்குக் கட்டணம் {fee}. "
                "எல்லாம் சேர்த்து இப்போ {cash} கட்டினா போதும்.",
    "enough": "இப்போ மொத்தம் {cash} போதும்.",
    "nothing": "இப்போ எதுவும் கட்ட வேண்டாம்.",
    "partly": "எல்லா கடனையும் இப்போ சரி பண்ண முடியாது. {cash} கட்டினா {jewel_obj}க் காப்பாத்தலாம். "
              "மத்த கடனுக்கு இன்னும் கொஞ்சம் நேரம் கேட்கலாம்.",
    "too_little": "இப்போ இருக்கிற பணத்துல சரி பண்ண முடியாது. நேரம் கேட்கலாம்.",
    "so_far": "இதுவரைக்கும் கணக்கு {cash}. {lender} சொல்ல வேண்டிய விவரம் இன்னும் வரல.",
    "no_answer_yet": "{lender} பதில் இன்னும் வரல."}

ENGLISH = {  # what each Tamil line means, shown under it and never spoken
    "must_check_payoff": "I spoke to lender {lender}. They say closing the whole loan costs {payoff}. "
                         "To give back just one {jewel}, they must ask their manager. Shall I tell them to ask?",
    "must_check": "{lender} must ask a manager. Shall I tell them to ask?",
    "unclear": "{lender} did not give a clear answer. Shall I ask the next question?",
    "refused": "Lender {lender} said they will not take extra jewellery.",
    "still_open": "We still don't know what lender {lender}'s manager said. Shall I ask again?",
    "new_plan": "Lender {lender} agreed to give back one {jewel}. The fee for that is {fee}. In total, {cash} is enough now.",
    "enough": "{cash} in total is now enough.",
    "nothing": "There is nothing to pay now.",
    "partly": "We can't fix every loan now. Paying {cash} would save the {jewel}. We can ask for a little more time on the rest.",
    "too_little": "The cash there is now cannot fix this. We can ask for time.",
    "so_far": "The sum so far is {cash}. {lender} still has to give one detail.",
    "no_answer_yet": "{lender} has not answered yet."}

JEWELS = {  # the Tamil word as the object of a sentence
    "bangle": "வளையலை", "necklace": "நெக்லஸை", "chain": "செயினை", "ring": "மோதிரத்தை", "earring": "கம்மலை", "jewel": "நகையை"}


def rupees(n):
    """₹1,50,000: the last three digits, then pairs."""
    head, tail = str(abs(n))[:-3], str(abs(n))[-3:]
    head = re.sub(r"(?<=\d)(?=(\d\d)+$)", ",", head)
    return ("−" if n < 0 else "") + "₹" + (head + "," if head else "") + tail


def spoken(text, language):
    """The same line, written so that Bulbul reads it aloud properly. Checked against real speech in docs/first-calls.md."""
    word = {"ta-IN": "ரூபாய்"}.get(language, "rupees")  # it ends "₹20,400" in the English word, even in Tamil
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


def read_back(n):
    """(what Midas says, what it means)"""
    if not n:
        return ASK["no_fee"], ASK_ENGLISH["no_fee"]
    return (ASK["read_back"].format(words=amount_words(n).capitalize(), digits=digit_words(n).capitalize()),
            ASK_ENGLISH["read_back"].format(amount=rupees(n)))
