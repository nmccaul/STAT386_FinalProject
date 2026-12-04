"""Collect Hacker News job posts and comment counts from the Algolia API."""

import json
import time
from pathlib import Path

import pandas as pd
import requests

from hiring_trends import features

API_URL = "https://hn.algolia.com/api/v1"
RAW_DIR = Path("data/raw/hn")
JOBS_CSV = Path("data/processed/hn_jobs.csv")


def get_json(url, params=None, tries=5):
    for i in range(tries):
        time.sleep(1)
        try:
            resp = requests.get(url, params=params, timeout=30)
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException:
            if i == tries - 1:
                raise
            time.sleep(30)


def find_hiring_threads():
    """Find every "Ask HN: Who is hiring?" thread and save the list.

    Returns:
        A list of dicts with thread_id, month and title, oldest first. Also
        written to RAW_DIR/hiring_threads.json.
    """
    data = get_json(
        f"{API_URL}/search_by_date",
        params={"tags": "story,author_whoishiring", "hitsPerPage": 1000},
    )
    threads = [
        {"thread_id": int(hit["objectID"]), "month": hit["created_at"][:7], "title": hit["title"]}
        for hit in data["hits"]
        if hit["title"].lower().startswith("ask hn: who is hiring?")
    ]
    threads.sort(key=lambda t: t["month"])
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    (RAW_DIR / "hiring_threads.json").write_text(json.dumps(threads, indent=2))
    return threads


def fetch_thread(thread_id):
    """Download one thread with all its comments, or read it if saved already.

    Args:
        thread_id: Hacker News item ID of the thread.

    Returns:
        The thread as a dict from the Algolia items API.
    """
    path = RAW_DIR / "jobs" / f"{thread_id}.json"
    if path.exists():
        return json.loads(path.read_text())
    data = get_json(f"{API_URL}/items/{thread_id}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data))
    return data


def thread_posts(thread):
    """Get the top-level comments (the job posts) from a thread.

    Args:
        thread: A thread from fetch_thread().

    Returns:
        A list of comment dicts that have text.
    """
    return [c for c in thread["children"] if c.get("text")]


def jobs_table():
    """Build the cleaned job posts table from the saved threads.

    Assumes scripts/collect_hn_jobs.py has already saved the threads to RAW_DIR.

    Returns:
        One row per post with post_id, month, company, header, remote and text.
        Exact repeats within a month are dropped.
    """
    threads = json.loads((RAW_DIR / "hiring_threads.json").read_text())
    rows = []
    for t in threads:
        for post in thread_posts(fetch_thread(t["thread_id"])):
            text = features.clean_html(post["text"])
            header = text.split("\n")[0]
            rows.append({
                "post_id": post["id"],
                "month": t["month"],
                "company": header.split("|")[0].strip() if "|" in header else None,
                "header": header,
                "remote": features.mentions(header, r"\bremote\b"),
                "text": text,
            })
    return pd.DataFrame(rows).drop_duplicates(subset=["month", "text"])


# Quotes match an exact word or phrase. Unquoted words can be anywhere in the
# comment, and the last one also matches longer words (junior matches juniors).
TALK_QUERIES = {
    "ai": '"AI"',
    "ai_junior": "AI junior",
    "ai_replace_developers": "AI replace developers",
    "vibe_coding": '"vibe coding"',
    "ai_engineer": '"AI engineer"',
    "layoffs": "layoffs",
}


def last_item_before(t):
    data = get_json(
        f"{API_URL}/search_by_date",
        params={"hitsPerPage": 1, "numericFilters": f"created_at_i<{int(t.timestamp())}"},
    )
    return int(data["hits"][0]["objectID"])


def comment_count(query, start, end):
    data = get_json(
        f"{API_URL}/search_by_date",
        params={
            "query": query,
            "tags": "comment",
            "hitsPerPage": 0,
            "typoTolerance": "false",
            "advancedSyntax": "true",
            "numericFilters": f"created_at_i>={int(start.timestamp())},created_at_i<{int(end.timestamp())}",
        },
    )
    # Algolia only estimates the count when there are too many hits, so split the window.
    if not data["exhaustiveNbHits"]:
        mid = start + (end - start) / 2
        return comment_count(query, start, mid) + comment_count(query, mid, end)
    return data["nbHits"]


def talk_counts():
    """Count Hacker News comments each month for every search in TALK_QUERIES.

    Appends to RAW_DIR/talk_counts.csv and skips months already there, so it
    can be stopped and rerun. Runs through last month.

    Returns:
        The full table of monthly counts, with hn_items as the month's total.
    """
    # Algolia only estimates the total for an empty query, so we use the jump
    # in item IDs (stories and comments) as the monthly total.
    path = RAW_DIR / "talk_counts.csv"
    done = pd.read_csv(path) if path.exists() else pd.DataFrame(columns=["month"])
    this_month = pd.Timestamp.today().to_period("M").to_timestamp()
    months = pd.date_range("2011-04-01", this_month, freq="MS", inclusive="left")
    for start in months:
        month = start.strftime("%Y-%m")
        if month in done["month"].values:
            continue
        end = start + pd.offsets.MonthBegin()
        row = {"month": month, "hn_items": last_item_before(end) - last_item_before(start)}
        for name, query in TALK_QUERIES.items():
            row[name] = comment_count(query, start, end)
        pd.DataFrame([row]).to_csv(path, mode="a", header=not path.exists(), index=False)
        print(row, flush=True)
    return pd.read_csv(path)
