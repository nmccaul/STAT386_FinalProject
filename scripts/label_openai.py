import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests
from dotenv import load_dotenv

from hiring_trends import hn

load_dotenv()
MODEL = "gpt-5.6-sol"
OUT = Path("data/labels/openai_labels.csv")
CHUNK = 5000

PROMPT = """You'll read one post from Hacker News "Who is hiring?". Answer three questions.

main_level: the level of the main job the post is hiring for. If it hires at several levels, pick the one the post emphasizes most, not the most junior. Use "unspecified" if the post doesn't say.
- intern, new grad, junior, mid, senior (includes staff, principal, lead), unspecified

hires_entry_level: true if the post is hiring for at least one intern, new grad, junior or entry-level role.

asks_for_ai_tools: true if the post asks candidates to use AI coding tools like Copilot, Cursor, Claude Code or ChatGPT in their own work, or says the team works AI-native. False if AI is only the product or the job builds AI."""

SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["main_level", "hires_entry_level", "asks_for_ai_tools"],
    "properties": {
        "main_level": {"type": "string", "enum": ["intern", "new grad", "junior", "mid", "senior", "unspecified"]},
        "hires_entry_level": {"type": "boolean"},
        "asks_for_ai_tools": {"type": "boolean"},
    },
}


def ask(text):
    body = {
        "model": MODEL,
        "response_format": {"type": "json_schema", "json_schema": {"name": "labels", "strict": True, "schema": SCHEMA}},
        "messages": [{"role": "system", "content": PROMPT}, {"role": "user", "content": text[:6000]}],
    }
    headers = {"Authorization": "Bearer " + os.environ["OPENAI_API_KEY"]}
    for attempt in range(6):
        try:
            resp = requests.post("https://api.openai.com/v1/chat/completions", json=body, headers=headers, timeout=120)
            resp.raise_for_status()
            return json.loads(resp.json()["choices"][0]["message"]["content"])
        except (requests.RequestException, ValueError, KeyError):
            time.sleep(2 ** attempt * 2)
    return {}


def main():
    posts = pd.read_csv(hn.JOBS_CSV, usecols=["post_id", "text"])
    if OUT.exists():
        done = pd.read_csv(OUT).dropna()
        done.to_csv(OUT, index=False)
        posts = posts[~posts["post_id"].isin(done["post_id"])]
    print(len(posts), "posts to label")

    # Labels in chunks so a crash only loses the current chunk.
    with ThreadPoolExecutor(max_workers=400) as pool:
        for start in range(0, len(posts), CHUNK):
            chunk = posts.iloc[start:start + CHUNK]
            answers = list(pool.map(ask, chunk["text"]))
            labels = pd.DataFrame(answers, columns=list(SCHEMA["properties"]))
            labels.insert(0, "post_id", chunk["post_id"].to_numpy())
            labels.to_csv(OUT, mode="a", header=not OUT.exists(), index=False)
            print(f"{start + len(chunk)}/{len(posts)}")


if __name__ == "__main__":
    main()
