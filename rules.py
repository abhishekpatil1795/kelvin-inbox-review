"""Ordered phrase rules. Keep match evidence from masked text only."""

import html
import re
import unicodedata

ID = re.compile(r"\b(SR|KH)[ -]+([0-9]+)\b", re.I)
DOC = re.compile(
    r"\b[a-z]{5}\d{4}[a-z]\b|(?<!\d)\d(?:[\W_]*\d){11}(?!\d)|"
    r"\b(?:d\.?o\.?b|date of birth|जन्म तिथि)\b[\s:=.-]*(?:\d{1,4}[\s./-]+(?:\w+)[\s,./-]+\d{1,4})",
    re.I,
)
CONTACT = re.compile(
    r"[\w.+-]+@[\w.-]+|(?<!\d)(?:\+?91[ ().-]*)?[6-9](?:[ ().-]*\d){9}(?!\d)"
)
PII = re.compile(f"(?:{DOC.pattern}|{CONTACT.pattern})", re.I)


def mask(text):
    # A five-digit reference next to another number must not become part of it.
    text = re.sub(
        r"(?:\+91[ ().-]*|\b91[ .-]+)[6-9](?:[ ().-]*\d){9}\b", "[CONTACT]", text
    )
    parts = re.split(r"(\b(?:SR|KH)[ -]+[0-9]{5}\b)", text, flags=re.I)
    return "".join(
        part if i % 2 else CONTACT.sub("[CONTACT]", DOC.sub("[REDACTED]", part))
        for i, part in enumerate(parts)
    )


def clean(text):
    value = unicodedata.normalize("NFKC", html.unescape(text))
    return re.sub(
        r"</?(?:p|br|b|i|em|span|div|strong|html|body|a|li|ul)\b[^<>]*>", " ", value
    ).casefold()


def words(pattern):
    # Python \b alone splits Devanagari combining marks.
    return re.compile(
        r"(?<![\w\u0900-\u097f])(?:\b|(?=[\u0900-\u097f]))(?:"
        + pattern
        + r")(?![\w\u0900-\u097f])",
        re.I | re.S,
    )


RULES = {
    "safety": words(
        r"burn(?:ing|t|s)?|smells?|smkoe|smok(?:e|ing)?|shock|sparks?|sparking|fire|aag|dhua[nm]?|"
        r"explod(?:e[ds]?|ing)|explosion|overheat(?:s|ing|ed)?|melting|electric(?:al)?\s+current|"
        r"kar[ae]nt|jal raha|blast|फट गया|अग्नि|आग|धुआ[ंँ]?|करंट|धमाका|पिघल(?:ना| रहा| गई)|"
        r"गर्म हो रहा|जल रहा|चिंगारी|झटका|बिजली का झटका"
    ),
    "abuse": words(
        r"rude|misconduct|cash|harasment|harass(?:ed|ing|ment)?|inappropriate(?:\s+behaviou?r)?|"
        r"wrong technician behaviou?r|abuse[d]?|abusive|molest(?:ed|ation)?|unwanted touch|"
        r"badtameezi|badtamizi|chedchad|extra\s+(?:money|paise|rs|rupees|₹\s*\d+)|"
        r"(?:asked for|demand(?:s|ed|ing)?|pay|give)\s+(?:an?\s+)?(?:extra\s+)?(?:rs\.?\s*\d*|rupees|₹\s*\d+|\d+\s*(?:rupees|rs))|"
        r"(?:rs\.?\s*\d+|\d+\s*(?:rupees|rs|rupaye|paise))\s*(?:extra|demanded|maange|mange)|"
        r"(?:पैसे|रुपये) मा[ंँ]ग(?:े|ा| रहा है)?|उत्पीड़न|बदतमीजी|छेड़छाड़|अनुचित व्यवहार|गाली"
    ),
    "legal": words(
        r"consumer\s+(?:forum|court|cort)|legal|lawyer|sue|police|fir|पुलिस|एफ\.?आई\.?आर|उपभोक्ता (?:अदालत|फोरम)"
    ),
    "invoice": words(r"invoice\b.*?\boverdue"),
    "sales": words(r"partnership\b.*?\bplatform|sales pitch"),
    "document": words(r"aadhaa?r|adhar|आधार|pan card|dob|date of birth|redacted"),
    "refund": words(r"refunds?|money back"),
    "cancel": words(r"cancel(?:lation|led|ing)?"),
    "install": words(r"installation"),
    "chaser": words(r"again|following up|still waiting|follow[- ]up"),
}
LOOP = words(
    r"ooo|out of (?:the )?office|auto(?:matic)?[- ](?:reply|response)|bounce[ds]?|"
    r"mail delivery (?:failed|subsystem)|delivery status notification|undeliverable|mailer-daemon"
)


def automated(msg):
    headers = {
        k.lower(): str(v).strip().lower() for k, v in msg.get("headers", {}).items()
    }
    return (
        headers.get("auto-submitted", "no") != "no"
        or "x-loop" in headers
        or headers.get("return-path") == "<>"
        or LOOP.search(msg["subject"])
        or LOOP.search(msg["sender"].split("@")[0] if msg.get("sender") else "")
        or LOOP.match(msg["body"].strip())
    )


def references(text):
    return {
        kind: {
            f"{kind}-{digits}"
            for prefix, digits in ID.findall(text)
            if prefix.upper() == kind
        }
        for kind in ("SR", "KH")
    }


def plain(text):
    normalized = ID.sub(lambda m: m[1] + "-" + m[2], text)
    body = re.sub(r"[.,!?\s]+", " ", normalized.replace(" - ", " ")).strip()
    subject = r"(?:status of my service request|when will my service happen ticket sr-\d+|status|service request status|technician visit|service request)"
    intent = (
        r"hi could you share the status of sr-\d+ thanks|please confirm the date|"
        r"(?:sr-\d+ )?status(?: please)?|can you tell me when sr-\d+ is scheduled i need to take leave from work|"
        r"my service sr-\d+ is it confirmed for tomorrow|hi sr-\d+ any update|"
        r"sr-\d+ kab hoga please batao|when is the visit|when is my visit scheduled"
    )
    return re.fullmatch(subject + " (?:" + intent + ")", body)
