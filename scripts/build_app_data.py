from pathlib import Path

import pandas as pd

from hiring_trends import analysis, features, hn

OUT_DIR = Path("data/app")


def main():
    text = pd.read_csv(hn.JOBS_CSV, usecols=["post_id", "text"])
    df = analysis.job_posts().merge(text, on="post_id")
    df["salary_usd"] = df["text"].map(features.usd_salary)
    # In 2026 dollars, and only filled for one post per company, role and year.
    paid = analysis.salary_posts()[["post_id", "salary_2026usd", "location"]]
    df = df.merge(paid, on="post_id", how="left")

    cols = ["post_id", "month", "year", "company", "jev_role", "jev_ai_type", "main_level", "hires_entry_level",
            "asks_for_ai_tools", "salary_usd", "salary_2026usd", "location"]
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    df[cols].to_csv(OUT_DIR / "posts.csv.gz", index=False)
    pd.read_csv(hn.RAW_DIR / "talk_counts.csv").to_csv(OUT_DIR / "talk_counts.csv", index=False)
    print(f"Saved {len(df)} posts to {OUT_DIR}")


if __name__ == "__main__":
    main()
