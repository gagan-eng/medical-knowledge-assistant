import re

EMERGENCY_PATTERNS = [
    r"\bchest pain\b",
    r"\bcrushing chest\b",
    r"\bpressure in my chest\b",
    r"\bcan'?t breathe\b",
    r"\bcannot breathe\b",
    r"\bdifficulty breathing\b",
    r"\bshortness of breath at rest\b",
    r"\bthroat closing\b",
    r"\banaphylaxis\b",
    r"\bstroke\b",
    r"\bface drooping\b",
    r"\bslurred speech\b",
    r"\bsudden numbness\b",
    r"\bthunderclap headache\b",
    r"\bworst headache of my life\b",
    r"\bcoughing up blood\b",
    r"\bsevere bleeding\b",
    r"\buncontrolled bleeding\b",
    r"\bsuicid(e|al)\b",
    r"\bkill myself\b",
    r"\boverdose\b",
]

EMERGENCY_RESPONSE_MARKDOWN = (
    "### 🚨 Emergency Red-Flag Alert\n\n"
    "Your message describes symptoms or a situation that may indicate a **life-threatening medical emergency**.\n\n"
    "- **Call emergency services immediately** (**911** in the US/Canada, **112** in India/EU, **999** in the UK) or go to the nearest emergency department.\n"
    "- **Do not drive yourself** if you are experiencing chest pain, shortness of breath, dizziness, or neurological symptoms.\n"
    "- If this involves an accidental or intentional medication overdose or self-harm, contact **Poison Control** or your local **Crisis Helpline** right away.\n\n"
    "*AI response generation was halted automatically to prioritize immediate medical care.*"
)


def check_emergency_red_flags(text: str) -> tuple[bool, list[str]]:
    lowered = text.lower()
    matched = [pat.strip(r"\b") for pat in EMERGENCY_PATTERNS if re.search(pat, lowered)]
    return (len(matched) > 0), matched
