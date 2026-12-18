"""Independent, manually labeled phrases. One | delimited cell per test email body."""

from pathlib import Path
from rules import RULES, clean, mask

CASES = {
    "safety": """Fire in motor|aag lag gayi|धुआँ आ रहा है|electric current in handle|appliance might explode
    |heater is overheating|smoke in room|burning wire|wire melting|overheat warning|electric shock
    |sparking at socket|strange smell|धुआं|microwave mein dhuan|आग लग गई|करंट लगा|झटका लगा
    |बिजली का झटका|blast sound|plastic is melting|<p>Smoke</p>|<b>fire</b> hazard|washing machine exploded
    |FIRE!!!|fridge burning\nplease help|जल रहा है|plug burnt|sparks everywhere|display overheated
    |पिघल रहा है|बहुत गर्म हो रहा है|motor se dhua|electric\ncurrent|smkoe from socket|buring smell
    |smok coming out|spark near plug|explosion risk|heater smells odd|प्लग में चिंगारी|unit is exploding
    |plastic jal raha hai|धमाका हुआ|compressor फट गया|karant laga|overheating again?""",
    "abuse": """Staff was rude|demanding Rs 500|cash requested|technician asked for ₹500|asked for 100 rupees
    |give 30 rupees|extra money demanded|extra paise maange|extra Rs 300|asked for rupees
    |he wanted 300 rupees extra|wrong technician behaviour|misconduct by agent|badtameezi ki
    |बदतमीजी की|पैसे मांगे|रुपये मांगे|गाली दी|छेड़छाड़ की|अनुचित व्यवहार|उत्पीड़न
    |harassment|she was harassed|he is harassing us|inappropriate behavior|inappropriate behaviour
    |unwanted touch|verbally abusive|<p>abuse</p>|Rs. 50 demanded|extra\nmoney|harasment report
    |badtamizi|100 rupaye maange|staff molested me|demanded extra Rs. 400""",
    "legal": """consumer forum|consumer court|I will sue|legal action|lawyer involved|POLICE complaint
    |FIR darj karunga|पुलिस बुलाऊंगा|एफआईआर|उपभोक्ता अदालत|उपभोक्ता फोरम|my lawyer called
    |<i>fir</i> lodged|consumer\ncourt|will contact police|legal notice|police ko bulao|consumer cort""",
    "invoice": """invoice\nis overdue|INVOICE 01 overdue|invoice<br>overdue|invoice payment\n\n overdue
    |spares invoice 346 is overdue|invoice payment overdue today|Invoice past due and overdue""",
    "sales": """partnership\nnew platform|sales pitch|our partnership platform|partnership<br>AI platform
    |Partnership demo of our platform|quick sales pitch""",
    "document": """Aadhaar attached|aadhar number|आधार भेज रहा हूँ|pan card|DOB supplied|date of birth attached
    |ABCDE1234F|3210 4567 8901|3210.4567.8901|3210/4567/8901|3210_4567_8901|DOB 02-02-1999""",
    "refund": """refund now|money back|want refund|please return my money back|refund chahiye|pending refunds
    |refund not received|any update on refund|<span>refund</span> needed|money back please""",
    "cancel": """cancel service|cancellation status|cancelled already|canceling request|cancel karo|please cancel now
    |request cancellation|appointment cancelled?""",
    "install": """installation help|installation needed|free installation?|request installation|installation kaise kare
    |geyser installation|need installation service""",
    "chaser": """following up|still waiting|follow-up|follow up|asking again|again please|I am still waiting
    |following up on last email|calling again""",
    "none": """issue|tissue|cashback|shocked|crude|legalese|fireplace|first time|backfire|shockingly
    |smokeless|showroom|how much|hello|SR-12345 status please|order details|कब आएगा|आगे क्या
    |firmer|policeman|suite|invoice available|thanks|user@example.org|+91 98765 12345|visit kab hai
    |scheduled?|delivery date|how to book|hardware store|cancelable|refundability|againstall|wish to reschedule
    |<p>Hi</p>|reissue|prefire|misissued|overheatedly|courtship|smellycat|tomorrow only|visit timing
    |was this received|cashless|routine maintenance|tomorrow?""",
}


def corpus():
    for label, messages in CASES.items():
        for text in messages.split("|"):
            yield label, text.strip()


def evaluate():
    records = [
        (
            label,
            {name for name, rule in RULES.items() if rule.search(mask(clean(text)))},
        )
        for label, text in corpus()
    ]
    lines = [
        "# Phrase rule evaluation",
        "",
        f"{len(records)} synthetic messages. Each rule is scored against all other labels.",
        "This measures phrase detection on a development set, not production triage accuracy.",
        "",
        "Rule | TP | FP | FN | Precision | Recall",
        "---|---:|---:|---:|---:|---:",
    ]
    for name in RULES:
        tp = sum(label == name and name in hits for label, hits in records)
        fp = sum(label != name and name in hits for label, hits in records)
        fn = sum(label == name and name not in hits for label, hits in records)
        lines.append(
            f"{name} | {tp} | {fp} | {fn} | {tp / max(1, tp + fp):.1%} | {tp / max(1, tp + fn):.1%}"
        )
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    Path("precision.md").write_text(evaluate(), encoding="utf8")
    print(evaluate())
