"""Summary tables built from the Jev labels."""

import re

import numpy as np
import pandas as pd

from hiring_trends import hn, jev

NOT_COMPANIES = {"", "remote", "onsite", "company", "location", "hiring", "hi", "worldwide"}


def company_key(header):
    # The company is usually the first chunk of the header, before a | or - or (.
    header = re.sub(r"https?://(www\.)?", "", str(header).lower())
    key = re.split(r"\||\s[-–—•/]\s|\(|,|:|\bis\b|\bin\b", header)[0].strip(" .[]")
    return None if key in NOT_COMPANIES else key


def job_posts():
    posts = pd.read_csv(hn.JOBS_CSV, usecols=["post_id", "month", "remote", "header"])
    labels = pd.read_csv(jev.LABELS_CSV)
    df = posts.merge(labels, on="post_id")
    df = df[df["jev_role"] != "not a job post"]
    df["year"] = df["month"].str[:4].astype(int)
    df["company"] = df["header"].map(company_key)
    return df.drop(columns="header")


def shares_by_year(df, col):
    shares = pd.crosstab(df["year"], df[col], normalize="index").round(3)
    shares.insert(0, "posts", df.groupby("year").size())
    return shares


def role_change(df, before=(2017, 2022), after=(2023, 2026), reps=1000, seed=386):
    # Each role's share after over its share before, so 1 means it moved with
    # the market. The same companies post month after month, so the 95% CI
    # comes from resampling companies instead of posts.
    df = df[df["year"].between(before[0], after[1])]
    period = np.where(df["year"] <= before[1], "before", "after")
    company = df["company"].fillna(df["post_id"].astype(str))
    counts = pd.crosstab(company, [period, df["jev_role"]])

    def ratio(totals):
        share_after = totals["after"].div(totals["after"].sum(axis=1), axis=0)
        share_before = totals["before"].div(totals["before"].sum(axis=1), axis=0)
        return share_after / share_before

    rng = np.random.default_rng(seed)
    n = len(counts)
    boot = []
    for _ in range(reps):
        weights = np.bincount(rng.integers(0, n, n), minlength=n)
        boot.append(weights @ counts.to_numpy())
    boot = ratio(pd.DataFrame(boot, columns=counts.columns))

    totals = counts.sum().to_frame().T
    out = pd.DataFrame({
        "before": totals["before"].iloc[0],
        "after": totals["after"].iloc[0],
        "ratio": ratio(totals).iloc[0],
        "low": boot.quantile(0.025),
        "high": boot.quantile(0.975),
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
