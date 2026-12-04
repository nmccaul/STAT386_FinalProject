"""Current job posts from company Greenhouse boards."""

import html
import json
import time
from pathlib import Path

import pandas as pd
import requests

from hiring_trends import features

API_URL = "https://boards-api.greenhouse.io/v1/boards/{slug}/jobs"
COMPANIES_CSV = Path("data/greenhouse_companies.csv")
RAW_DIR = Path("data/raw/greenhouse")
JOBS_CSV = Path("data/processed/greenhouse_jobs.csv")
# Same table without the job text. Committed, since boards change every day.
SNAPSHOT_CSV = Path("data/greenhouse_jobs.csv.gz")


def fetch_board(slug):
    # Jobs come down once filled, so keep the first pull and never overwrite it.
    path = RAW_DIR / f"{slug}.json"
    if path.exists():
        return json.loads(path.read_text())
    time.sleep(1)
    resp = requests.get(API_URL.format(slug=slug), params={"content": "true"}, timeout=60)
    resp.raise_for_status()
    data = {"pulled": pd.Timestamp.today().strftime("%Y-%m-%d"), "jobs": resp.json()["jobs"]}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data))
    return data


def jobs_table():
    companies = pd.read_csv(COMPANIES_CSV)
    rows = []
    for c in companies.itertuples():
        path = RAW_DIR / f"{c.slug}.json"
        if not path.exists():
            continue
        board = json.loads(path.read_text())
        for job in board["jobs"]:
            # content is escaped HTML, so unescape before stripping tags
            text = features.clean_html(html.unescape(job["content"]))
            salary = features.parse_salary(text)
            rows.append({
                "job_id": job["id"],
                "company": c.company,
                "industry": c.industry,
                "pulled": board["pulled"],
                "title": job["title"],
                "location": job["location"]["name"],
                "url": job["absolute_url"],
                "currency": salary[0] if salary else None,
                "salary_low": salary[1] if salary else None,
                "salary_high": salary[2] if salary else None,
                "text": text,
            })
    return pd.DataFrame(rows).drop_duplicates(subset="job_id")
