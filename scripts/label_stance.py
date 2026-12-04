from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
from dotenv import find_dotenv, load_dotenv

from hiring_trends import stance

load_dotenv(find_dotenv(usecwd=True))

ROOT = Path(__file__).resolve().parent.parent
SAMPLE_CSV = ROOT / "data/raw/hn/stance_sample.csv"
LABELS_CSV = ROOT / "data/labels/stance.csv"
CHECK_CSV = ROOT / "data/labels/stance_check.csv"
YEARS = [2023, 2024, 2025, 2026]
PER_YEAR = 100


def sample():
    skip = stance.whoishiring_story_ids()
    parts = []
    for claim in stance.CLAIMS:
        for year in YEARS:
            pool = stance.candidates(claim, year)
            pool = pool[~pool["story_id"].isin(skip) & (pool["text"].str.len() > 0)]
            picked = pool.sample(min(PER_YEAR, len(pool)), random_state=0)
            parts.append(picked.assign(claim=claim, year=year))
            print(f"{claim} {year}: {len(picked)} of {len(pool)}", flush=True)
    SAMPLE_CSV.parent.mkdir(parents=True, exist_ok=True)
    pd.concat(parts).to_csv(SAMPLE_CSV, index=False)


def summary(labels):
    shares = pd.crosstab([labels["claim"], labels["year"]], labels["stance"], normalize="index")
    out = shares.reindex(columns=stance.STANCES, fill_value=0).round(2)
    out.insert(0, "n", labels.groupby(["claim", "year"]).size())
    return out


def main():
    if not SAMPLE_CSV.exists():
        sample()
    comments = pd.read_csv(SAMPLE_CSV)
    with ThreadPoolExecutor(max_workers=50) as pool:
        comments["stance"] = list(pool.map(stance.label_comment, comments["claim"], comments["text"]))
    print(f"{comments['stance'].isna().sum()} failed")
    comments = comments.dropna(subset=["stance"])

    comments["snippet"] = comments["text"].str.replace(r"\s+", " ", regex=True).str.slice(0, 200)
    comments[["comment_id", "claim", "year", "stance", "snippet"]].to_csv(LABELS_CSV, index=False)

    check = comments.groupby("claim").sample(15, random_state=1)
    check["link"] = "https://news.ycombinator.com/item?id=" + check["comment_id"].astype(str)
    check["our_stance"] = ""
    check[["comment_id", "claim", "year", "link", "text", "stance", "our_stance"]].to_csv(CHECK_CSV, index=False)

    print(summary(comments).to_string())


if __name__ == "__main__":
    main()
