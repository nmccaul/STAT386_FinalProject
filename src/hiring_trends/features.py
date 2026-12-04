"""Keyword rules for job post text."""

import html
import re

# Checked in order, so a post hiring juniors and seniors counts as junior.
SENIORITY_PATTERNS = {
    "intern": r"\bintern(s|ship|ships)?\b",
    "new grad": r"\bnew[ -]?grads?\b|\bentry[ -]level\b|\brecent grad(uate)?s?\b",
    "junior": r"\bjunior\b|\bjr\.?\b",
    "senior": r"\bsenior\b|\bsr\.?\b|\bstaff\b|\bprincipal\b|\blead\b",
}

# (?<!\.) skips domains like company.ai
AI_PATTERN = (
    r"(?<!\.)\bAI\b|\bA\.I\.|\bartificial intelligence\b|\bmachine learning\b|\bML\b"
    r"|\bdeep learning\b|\bLLMs?\b|\blarge language models?\b|\bGPT|\bgenerative\b"
)

ROLE_PATTERNS = {
    "frontend": r"front[- ]?end|\breact\b",
    "backend": r"back[- ]?end",
    "full stack": r"full[- ]?stack",
    "mobile": r"\bios\b|android|mobile",
    "devops/infra": r"devops|\bsre\b|site reliability|infrastructure",
    "data scientist": r"data scien",
    "data engineer": r"data engineer",
    "ML engineer": r"machine learning engineer|\bml engineer|mlops",
    "AI engineer": r"\bai engineer|llm engineer|applied ai|ai/ml engineer",
    "security": r"security engineer|appsec|infosec",
    "QA/test": r"\bqa\b|quality assurance|test engineer|sdet",
    "designer": r"designer|\bux\b",
    "product manager": r"product manager",
    "sales/solutions": r"account executive|\bsales\b|customer success|solutions engineer|forward[- ]deployed",
}

BUILDS_AI_PATTERN = ROLE_PATTERNS["ML engineer"] + "|" + ROLE_PATTERNS["AI engineer"]
USES_AI_PATTERN = (
    r"\bcursor\b|copilot|claude code|\bcodex\b|windsurf|ai[- ]native|ai[- ]first|vibe[- ]?cod"
)


AMOUNT = r"(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s*(k)?"
SYMBOLS = {"$": "USD", "£": "GBP", "€": "EUR"}
# Letters stuck to the dollar sign, like C$ or AU$.
PREFIXES = {"C": "CAD", "CA": "CAD", "A": "AUD", "AU": "AUD", "NZ": "NZD", "S": "SGD", "SG": "SGD", "HK": "HKD", "US": "USD"}
PREFIX = r"(?-i:CA|C|AU|A|NZ|SG|S|HK|US)"
CODES = r"USD|CAD|AUD|NZD|SGD|HKD|GBP|EUR|CHF|PLN|SEK|DKK|NOK|INR|JPY|MXN|BRL|ILS"
SALARY_PATTERN = (
    rf"(?:\b({PREFIX}))?([$£€])\s*{AMOUNT}(?:\s*(?:-|–|—|to)\s*{PREFIX}?[$£€]?\s*{AMOUNT})?(?:\s*((?-i:{CODES}))\b)?"
)
# Anything outside this is hourly pay, funding or a typo, not a yearly salary.
SALARY_RANGE = (20_000, 1_000_000)


def clean_html(text):
    text = text.replace("<p>", "\n")
    text = re.sub(r"<[^>]+>", "", text)
    return html.unescape(text).strip()


def mentions(text, pattern):
    return bool(re.search(pattern, text, re.IGNORECASE))


def seniority(text):
    for level, pattern in SENIORITY_PATTERNS.items():
        if mentions(text, pattern):
            return level
    return "unspecified"


def roles(text):
    return [role for role, pattern in ROLE_PATTERNS.items() if mentions(text, pattern)]


def ai_type(text):
    if mentions(text, BUILDS_AI_PATTERN):
        return "builds AI"
    if mentions(text, USES_AI_PATTERN):
        return "uses AI"
    return "none"


def to_number(num, k):
    value = float(num.replace(",", ""))
    return value * 1000 if k else value


# First yearly salary in the text as (currency, low, high), or None.
def parse_salary(text):
    for m in re.finditer(SALARY_PATTERN, text, re.IGNORECASE):
        prefix, symbol, num1, k1, num2, k2, code = m.groups()
        # A code after the amount wins, so $58,000 CAD is CAD.
        currency = code or PREFIXES.get(prefix) or SYMBOLS[symbol]
        # In "$120-160k" the k on the second number applies to both.
        low = to_number(num1, k1 or (num2 and k2))
        high = to_number(num2, k2) if num2 else low
        if SALARY_RANGE[0] <= low <= high <= SALARY_RANGE[1]:
            return currency, low, high
    return None
