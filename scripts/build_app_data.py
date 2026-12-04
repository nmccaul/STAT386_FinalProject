from pathlib import Path

import pandas as pd

from hiring_trends import analysis, features, hn

OUT_DIR = Path("data/app")


def main():
    text = pd.read_csv(hn.JOBS_CSV, usecols=["post_id", "header", "text"])
    df = analysis.job_posts().merge(text, on="post_id")
    salary = df["text"].map(features.parse_salary)
    df["salary_usd"] = salary.map(lambda s: (s[1] + s[2]) / 2 if s and s[0] == "$" else None)
    df["header"] = df["header"].str.slice(0, 200)

    cols = ["post_id", "month", "year", "header", "jev_role", "jev_seniority", "jev_ai_type", "salary_usd"]
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    df[cols].to_csv(OUT_DIR / "posts.csv.gz", index=False)
    pd.read_csv(hn.RAW_DIR / "talk_counts.csv").to_csv(OUT_DIR / "talk_counts.csv", index=False)
    print(f"Saved {len(df)} posts to {OUT_DIR}")


if __name__ == "__main__":
    main()
