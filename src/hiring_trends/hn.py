"""Collect Hacker News job posts and comment counts from the Algolia API."""

import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests

from hiring_trends import features

API_URL = "https://hn.algolia.com/api/v1"
RAW_DIR = Path("data/raw/hn")
JOBS_CSV = Path("data/processed/hn_jobs.csv")


requests_made = 0
count_lock = threading.Lock()


def get_json(url, params=None, tries=10):
    global requests_made
    for i in range(tries):
        with count_lock:
            requests_made += 1
        try:
            resp = requests.get(url, params=params, timeout=30)
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException:
            # Usually a 429 or 403 from Algolia's rate limit, so wait longer each time.
            if i == tries - 1:
                raise
            time.sleep(5 * (i + 1))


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
    "vibe_coding": '"vibe coding"',
    "ai_engineer": '"AI engineer"',
    "layoffs": "layoffs",
}

# Algolia has no OR, so AI replacing developers is every comment that matches
# any of these searches, each comment counted once.
REPLACE_QUERIES = []
for verb in ["replace", "replaces", "replacing", "replaced"]:
    for role in ["developers", "engineers", "programmers", "devs", "coders"]:
        REPLACE_QUERIES.append(f'"AI" {verb} {role}')


def find_job_threads():
    # Who is hiring, Who wants to be hired and Freelancer threads. Their
    # comments are job ads, so we leave them out of the talk counts.
    data = get_json(
        f"{API_URL}/search_by_date",
        params={"tags": "story,author_whoishiring", "hitsPerPage": 1000},
    )
    rows = []
    for hit in data["hits"]:
        title = hit["title"].lower()
        if "who is hiring" in title or "who wants to be hired" in title or "freelancer" in title:
            rows.append({"thread_id": hit["objectID"], "created": pd.Timestamp(hit["created_at"][:10])})
    return pd.DataFrame(rows)


def last_item_before(t):
    data = get_json(
        f"{API_URL}/search_by_date",
        params={"hitsPerPage": 1, "numericFilters": f"created_at_i<{int(t.timestamp())}"},
    )
    return int(data["hits"][0]["objectID"])


def search_comments(query, start, end, tags="comment", hits=0):
    return get_json(
        f"{API_URL}/search_by_date",
        params={
            "query": query,
            "tags": tags,
            "hitsPerPage": hits,
            "attributesToRetrieve": "story_id",
            "typoTolerance": "false",
            "advancedSyntax": "true",
            "numericFilters": f"created_at_i>={int(start.timestamp())},created_at_i<{int(end.timestamp())}",
        },
    )


def comment_count(query, start, end, tags="comment"):
    data = search_comments(query, start, end, tags)
    # Algolia only estimates the count when there are too many hits, so split the window.
    if not data["exhaustiveNbHits"]:
        mid = start + (end - start) / 2
        return comment_count(query, start, mid, tags) + comment_count(query, mid, end, tags)
    return data["nbHits"]


def comment_hits(query, start, end):
    data = search_comments(query, start, end, hits=1000)
    # Algolia returns at most 1000 hits, so split the window if there are more.
    if data["nbHits"] > 1000:
        mid = start + (end - start) / 2
        return comment_hits(query, start, mid) + comment_hits(query, mid, end)
    return data["hits"]


def talk_count(query, start, end, job_ids):
    count = comment_count(query, start, end)
    if count > 0 and job_ids:
        tags = "comment,(" + ",".join(f"story_{i}" for i in job_ids) + ")"
        count -= comment_count(query, start, end, tags)
    return count


def replace_count(start, end, job_ids):
    ids = set()
    for query in REPLACE_QUERIES:
        for hit in comment_hits(query, start, end):
            # A few comments have no story_id.
            if str(hit.get("story_id")) not in job_ids:
                ids.add(hit["objectID"])
    return len(ids)


def month_counts(start, job_threads):
    end = start + pd.offsets.MonthBegin()
    # Algolia only estimates the total for an empty query, so we use the jump
    # in item IDs (stories and comments) as the monthly total.
    row = {"month": start.strftime("%Y-%m"), "hn_items": last_item_before(end) - last_item_before(start)}

    # A thread posted late last month can still get comments this month.
    recent = job_threads[(job_threads["created"] >= start - pd.offsets.MonthBegin()) & (job_threads["created"] < end)]
    job_ids = set(recent["thread_id"])

    row["ai"] = talk_count(TALK_QUERIES["ai"], start, end, job_ids)
    row["ai_junior"] = talk_count(TALK_QUERIES["ai_junior"], start, end, job_ids)
    row["ai_replace_developers"] = replace_count(start, end, job_ids)
    row["vibe_coding"] = talk_count(TALK_QUERIES["vibe_coding"], start, end, job_ids)
    row["ai_engineer"] = talk_count(TALK_QUERIES["ai_engineer"], start, end, job_ids)
    row["layoffs"] = talk_count(TALK_QUERIES["layoffs"], start, end, job_ids)
    return row


def talk_counts(path=RAW_DIR / "talk_counts.csv", workers=8):
    """Count Hacker News comments each month for each search, leaving out job threads.

    Appends to path and skips months already there, so it can be stopped and
    rerun. Runs through last month, a few months at a time in parallel.

    Returns:
        The full table of monthly counts, with hn_items as the month's total.
    """
    done = pd.read_csv(path) if path.exists() else pd.DataFrame(columns=["month"])
    job_threads = find_job_threads()
    this_month = pd.Timestamp.today().to_period("M").to_timestamp()
    months = pd.date_range("2011-04-01", this_month, freq="MS", inclusive="left")
    todo = [m for m in months if m.strftime("%Y-%m") not in done["month"].values]

    # Months run in parallel. Each row is saved as soon as it's done, so a rerun picks up where it left off.
    with ThreadPoolExecutor(workers) as pool:
        for row in pool.map(lambda start: month_counts(start, job_threads), todo):
            pd.DataFrame([row]).to_csv(path, mode="a", header=not path.exists(), index=False)
            print(row, flush=True)
    print(f"{requests_made} requests to Algolia")
    return pd.read_csv(path)
