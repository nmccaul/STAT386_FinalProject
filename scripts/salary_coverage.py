from pathlib import Path

import pandas as pd

from hiring_trends import analysis, features, hn

OUT = Path("data/processed/salary_coverage.csv")


def main():
    text = pd.read_csv(hn.JOBS_CSV, usecols=["post_id", "text"])
    df = analysis.job_posts().merge(text, on="post_id")
    df["has_salary"] = df["text"].map(features.parse_salary).notna()
    df["usd_mid"] = df["text"].map(features.usd_salary)

    out = df.groupby("year").agg(
        posts=("post_id", "size"),
        has_salary=("has_salary", "mean"),
        median_usd_mid=("usd_mid", "median"),
    ).round(3)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT)
    print(out.to_string())


if __name__ == "__main__":
    main()
