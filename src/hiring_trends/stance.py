"""Sample Hacker News comments about AI claims and label whether they agree."""

import json
import os
import time

import pandas as pd
import requests

from hiring_trends import features

API_URL = "https://hn.algolia.com/api/v1"
OPENAI_URL = "https://api.openai.com/v1/chat/completions"
MODEL = "gpt-5.6-sol"
MAX_CHARS = 3000

CLAIMS = {
    "ai_junior": {
        "claim": "AI is cutting jobs or hiring for junior and entry-level developers.",
        "queries": ['"AI" junior jobs', '"AI" junior hiring', '"AI" "junior developers"', '"AI" "entry level"'],
    },
    "ai_replace_developers": {
        "claim": "AI will replace software developers, programmers or engineers, or is already replacing them.",
        "queries": ["AI replace developers", "AI replace engineers", "AI replace programmers"],
    },
    "vibe_coding": {
        "claim": "Vibe coding (building software by prompting AI without closely reading the code) is a good way to build software, or is how people build software now.",
        "queries": ['"vibe coding"'],
    },
    "ai_engineer": {
        "claim": "AI engineer is a hot, in-demand or new kind of job.",
        "queries": ['"AI engineer"'],
    },
}

STANCES = ["agrees", "disagrees", "mixed or unsure", "analogy or joke", "off topic"]

PROMPT = """Here is a Hacker News comment and a claim. What is the comment's stance on the claim?

- agrees: the commenter says or clearly implies the claim is true.
- disagrees: the commenter says the claim is false or pushes back on it.
- mixed or unsure: the commenter discusses the claim but sees both sides, thinks it's only partly true, or doesn't take a clear side.
- analogy or joke: the words are used in a different sense, like comparing an LLM to a junior developer, calling an AI agent an "AI engineer", or a joke.
- off topic: the comment doesn't speak to the claim.

Judge what the commenter believes, not what they quote or report others saying.

Claim: {claim}

Comment:
{text}"""

SCHEMA = {
    "name": "stance",
    "strict": True,
    "schema": {
        "type": "object",
        "properties": {"stance": {"type": "string", "enum": STANCES}},
        "required": ["stance"],
        "additionalProperties": False,
    },
}


def get_json(path, params):
    for attempt in range(5):
        time.sleep(0.3)
        try:
            resp = requests.get(f"{API_URL}/{path}", params=params, timeout=30)
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException:
            if attempt == 4:
                raise
            time.sleep(10)


def whoishiring_story_ids():
    """Get the IDs of every story posted by the "Who is hiring?" bot.

    Returns:
        A set of story IDs, so their comments can be left out.
    """
    ids = set()
    page = 0
    while True:
        data = get_json("search_by_date", {"tags": "story,author_whoishiring", "hitsPerPage": 1000, "page": page})
        ids.update(int(hit["objectID"]) for hit in data["hits"])
        page += 1
        if page >= data["nbPages"]:
            return ids


def search_comments(query, start, end):
    data = get_json("search_by_date", {
        "query": query,
        "tags": "comment",
        "hitsPerPage": 1000,
        "typoTolerance": "false",
        "advancedSyntax": "true",
        "numericFilters": f"created_at_i>={int(start.timestamp())},created_at_i<{int(end.timestamp())}",
    })
    return [
        {
            "comment_id": int(hit["objectID"]),
            "story_id": hit.get("story_id"),
            "created_at": hit["created_at"],
            "text": features.clean_html(hit.get("comment_text") or ""),
        }
        for hit in data["hits"]
    ]


def candidates(claim, year):
    """Search for comments that might be about a claim in one year.

    Args:
        claim: A key in CLAIMS, like "ai_junior".
        year: Year to search, month by month.

    Returns:
        One row per comment with comment_id, story_id, created_at and text.
    """
    rows = []
    for start in pd.date_range(f"{year}-01-01", f"{year}-12-01", freq="MS"):
        end = start + pd.offsets.MonthBegin()
        for query in CLAIMS[claim]["queries"]:
            rows += search_comments(query, start, end)
    if not rows:
        return pd.DataFrame(columns=["comment_id", "story_id", "created_at", "text"])
    return pd.DataFrame(rows).drop_duplicates("comment_id")


def label_comment(claim, text):
    """Ask an OpenAI model for a comment's stance on a claim.

    Needs OPENAI_API_KEY in the environment.

    Args:
        claim: A key in CLAIMS.
        text: Comment text.

    Returns:
        One of STANCES, or None if every try failed.
    """
    body = {
        "model": MODEL,
        "messages": [{"role": "user", "content": PROMPT.format(claim=CLAIMS[claim]["claim"], text=text[:MAX_CHARS])}],
        "response_format": {"type": "json_schema", "json_schema": SCHEMA},
    }
    headers = {"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}"}
    for attempt in range(4):
        try:
            resp = requests.post(OPENAI_URL, json=body, headers=headers, timeout=120)
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]
            return json.loads(content)["stance"]
        except (requests.RequestException, KeyError, ValueError):
            if attempt == 3:
                return None
            time.sleep(5 * (attempt + 1))
