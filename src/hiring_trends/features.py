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


SYMBOLS = {"$": "USD", "£": "GBP", "€": "EUR"}
CODES = r"USD|CAD|AUD|NZD|SGD|GBP|EUR|CHF|PLN|SEK|DKK|NOK|INR|JPY|MXN|BRL|ILS"

# Pieces of a salary like "$120k/yr - $160k/yr USD" or "$80,000 and $120,000".
SYMBOL = r"([$£€])\s*"
NUMBER = r"(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s*(k)?"
PER_YEAR = r"(?:\s*/\s*(?:yr|year)|\s+(?:per|a)\s+year)?"
TO = r"\s*(?:-|–|—|to|and)\s*"
CODE = rf"(?:\s*\(?((?-i:{CODES}))\b)?"
# The first $ can be missing, like 140K-$180K, if the number looks like pay (140k or 140,000).
BARE = r"(?<![\w.,$£€])(?=\d{2,3}(?:k|,\d{3}))"
SALARY_PATTERN = rf"(?:{SYMBOL}|{BARE}){NUMBER}{PER_YEAR}(?:{TO}(?:{SYMBOL})?{NUMBER}{PER_YEAR})?{CODE}"
SALARY_RANGE = (20_000, 1_000_000)
# Amounts near these words are funding, revenue, prices or monthly, not yearly pay.
NOT_PAY = (
    r"\bmonth|/\s*mo\b|\brais|\bseed\b|\bfund|revenue(?! share)|\barr\b|\bmrr\b|valuation|\bvalued\b"
    r"|\bhouses?\b|\bhomes\b|home prices|\brent\b"
)


def clean_html(text):
    """Turn Hacker News comment HTML into plain text.

    Args:
        text: Comment HTML from the Algolia API.

    Returns:
        Plain text, with each <p> on a new line.
    """
    text = text.replace("<p>", "\n")
    text = re.sub(r"<[^>]+>", "", text)
    return html.unescape(text).strip()


def mentions(text, pattern):
    """Check if a regex matches anywhere in the text, ignoring case.

    Args:
        text: Text to search.
        pattern: Regex, like AI_PATTERN.

    Returns:
        True if it matches.
    """
    return bool(re.search(pattern, text, re.IGNORECASE))


def seniority(text):
    """Guess a post's level with keyword rules.

    Args:
        text: Post header or full text.

    Returns:
        The first level in SENIORITY_PATTERNS that matches, or "unspecified".
    """
    for level, pattern in SENIORITY_PATTERNS.items():
        if mentions(text, pattern):
            return level
    return "unspecified"


def roles(text):
    """Find every role a post mentions with keyword rules.

    Args:
        text: Post header or full text.

    Returns:
        A list of role names from ROLE_PATTERNS.
    """
    return [role for role, pattern in ROLE_PATTERNS.items() if mentions(text, pattern)]


def ai_type(text):
    """Guess how AI relates to a job with keyword rules.

    Args:
        text: Post text.

    Returns:
        "builds AI", "uses AI" or "none".
    """
    if mentions(text, BUILDS_AI_PATTERN):
        return "builds AI"
    if mentions(text, USES_AI_PATTERN):
        return "uses AI"
    return "none"


def to_number(num, k):
    value = float(num.replace(",", ""))
    return value * 1000 if k else value


def near_words(text, start, end, pattern):
    # Look a few words either side, but not past a |, a new line or the end of a sentence.
    before = re.split(r"[|\n]|\. ", text[max(0, start - 40):start])[-1]
    after = re.split(r"[|\n]|\. ", text[end:end + 25])[0]
    return mentions(before + " " + after, pattern)


def other_dollar(text, start):
    # A$, C$ and HK$ aren't US dollars, but US$ and USD$ are.
    before = text[max(0, start - 3):start].lower()
    return before[-1:].isalpha() and not before.endswith(("us", "usd"))


def parse_salary(text):
    """Find the first yearly salary in a post.

    Amounts next to funding or price words, and amounts outside SALARY_RANGE,
    are skipped.

    Args:
        text: Post text, like "Backend | $120k - $160k | Remote".

    Returns:
        A tuple of (currency, low, high), like ("USD", 120000.0, 160000.0),
        or None if no salary is found.
    """
    for m in re.finditer(SALARY_PATTERN, text, re.IGNORECASE):
        symbol1, num1, k1, symbol2, num2, k2, code = m.groups()
        symbol = symbol1 or symbol2
        if not symbol or near_words(text, m.start(), m.end(), NOT_PAY):
            continue
        if symbol1 == "$" and other_dollar(text, m.start()):
            continue
        currency = code or SYMBOLS[symbol]
        low = to_number(num1, k1 or (num2 and k2))
        high = to_number(num2, k2) if num2 else low
        # A smaller second amount, like "$180k - $210", is a typo, so keep the first.
        if high < low and symbol1:
            high = low
        if SALARY_RANGE[0] <= low <= high <= SALARY_RANGE[1]:
            return currency, low, high
    return None


def usd_salary(text):
    """Get the middle of a post's salary range if it's in US dollars.

    Args:
        text: Post text.

    Returns:
        The salary as a float, or None if there's no USD salary.
    """
    salary = parse_salary(text)
    if salary and salary[0] == "USD":
        return (salary[1] + salary[2]) / 2
    return None
