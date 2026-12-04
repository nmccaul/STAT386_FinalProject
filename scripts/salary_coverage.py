from pathlib import Path

import pandas as pd

from hiring_trends import analysis, features, hn

OUT = Path("data/processed/salary_coverage.csv")


def main():
    text = pd.read_csv(hn.JOBS_CSV, usecols=["post_id", "text"])
    df = analysis.job_posts().merge(text, on="post_id")
    df["has_salary"] = df["text"].map(features.parse_salary).notna()
    coverage = df.groupby("year").agg(posts=("post_id", "size"), has_salary=("has_salary", "mean"))

    # Pay laws around 2021-23 changed which posts list a salary, so check how senior they are too.
    paid = analysis.salary_posts()
    paid["senior"] = paid["jev_seniority"] == "senior"
    salaries = paid.groupby("year").agg(
        usd_salaries=("salary_usd", "size"),
        median_usd=("salary_usd", "median"),
        median_2026usd=("salary_2026usd", "median"),
        senior_share=("senior", "mean"),
    )
    out = coverage.join(salaries).round(3)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT)
    print(out.to_string())


if __name__ == "__main__":
    main()
