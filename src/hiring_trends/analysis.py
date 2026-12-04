"""Summary tables built from the Jev labels."""

import numpy as np
import pandas as pd

from hiring_trends import features, hn, jev


def job_posts():
    posts = pd.read_csv(hn.JOBS_CSV, usecols=["post_id", "month", "remote"])
    labels = pd.read_csv(jev.LABELS_CSV)
    df = posts.merge(labels, on="post_id")
    df = df[df["jev_role"] != "not a job post"]
    df["year"] = df["month"].str[:4].astype(int)
    return df


def shares_by_year(df, col):
    shares = pd.crosstab(df["year"], df[col], normalize="index").round(3)
    shares.insert(0, "posts", df.groupby("year").size())
    return shares


def role_change(df, before=(2017, 2022), after=(2023, 2026)):
    # Each role's share after over its share before, so 1 means it moved with
    # the market. The 95% CI uses the standard error of a log ratio of proportions.
    df = df.assign(period=pd.cut(df["year"], [before[0] - 1, before[1], after[1]], labels=["before", "after"]))
    counts = pd.crosstab(df["jev_role"], df["period"])
    totals = counts.sum()
    ratio = (counts["after"] / totals["after"]) / (counts["before"] / totals["before"])
    se = np.sqrt(1 / counts["after"] - 1 / totals["after"] + 1 / counts["before"] - 1 / totals["before"])
    out = pd.DataFrame({
        "before": counts["before"],
        "after": counts["after"],
        "ratio": ratio,
        "low": ratio * np.exp(-1.96 * se),
        "high": ratio * np.exp(1.96 * se),
    })
    return out.sort_values("ratio").round(3)


def entry_level_share(df):
    # Share of posts that state a level and hire intern, new grad or junior.
    stated = df[df["jev_seniority"] != "unspecified"]
    entry = stated["jev_seniority"].isin(["intern", "new grad", "junior"])
    return entry.groupby(stated["year"]).mean()


def posts_per_month(df):
    return df.groupby("year").size() / df.groupby("year")["month"].nunique()


def claim_talk():
    # Each claim's comments as a share of all comments that say "AI", by year.
    df = pd.read_csv(hn.RAW_DIR / "talk_counts.csv")
    df["year"] = df["month"].str[:4].astype(int)
    totals = df.drop(columns="month").groupby("year").sum()
    claims = [q for q in hn.TALK_QUERIES if q not in ("ai", "layoffs")]
    return totals[claims].div(totals["ai"], axis=0)


def salary_posts():
    text = pd.read_csv(hn.JOBS_CSV, usecols=["post_id", "text"])
    df = job_posts().merge(text, on="post_id")
    df["salary_usd"] = df["text"].map(features.usd_salary)
    return df[df["salary_usd"].notna()].drop(columns="text")


def median_ci(values, n_boot=2000, seed=0):
    rng = np.random.default_rng(seed)
    values = np.asarray(values)
    boots = np.median(rng.choice(values, (n_boot, len(values))), axis=1)
    return np.median(values), *np.percentile(boots, [2.5, 97.5])
