"""Summary tables built from the Jev labels."""

import re

import numpy as np
import pandas as pd

from hiring_trends import features, hn, jev

# BLS CPI-U annual averages (US city average, 1982-84 = 100). 2025 is rounded and 2026 is our estimate.
CPI = {
    2011: 224.9, 2012: 229.6, 2013: 233.0, 2014: 236.7, 2015: 237.0, 2016: 240.0,
    2017: 245.1, 2018: 251.1, 2019: 255.7, 2020: 258.8, 2021: 271.0, 2022: 292.7,
    2023: 304.7, 2024: 313.7, 2025: 322.2, 2026: 331.0,
}

# Checked in order against the post header, so "SF or remote" counts as SF.
LOCATIONS = {
    "SF Bay": r"san francisco|\bsf\b|bay area|palo alto|mountain view|menlo park|redwood city|san mateo"
              r"|san jose|sunnyvale|santa clara|cupertino|oakland|berkeley|emeryville",
    "NYC": r"new york|\bnyc\b|brooklyn|manhattan",
    "Seattle": r"seattle|bellevue|redmond|kirkland",
    "remote": r"(?<!no )\bremote\b",
    "outside US": r"london|\buk\b|europe|\beu\b|germany|berlin|munich|amsterdam|netherlands|paris|france|dublin"
                  r"|ireland|spain|barcelona|lisbon|zurich|switzerland|sweden|stockholm|poland|canada|toronto"
                  r"|vancouver|montreal|ontario|australia|sydney|melbourne|india|bangalore|israel|tel aviv"
                  r"|singapore|japan|tokyo|brazil|mexico|hong kong",
}

NOT_COMPANIES = {"", "remote", "onsite", "company", "location", "hiring", "hi", "worldwide"}


def company_key(header):
    # The company is usually the first part of the header, like "Acme | Backend Engineer | Remote".
    header = str(header).lower().replace("https://", "").replace("http://", "").replace("www.", "")
    key = re.split(r"\||\(| - |,|:", header)[0].strip(" .")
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


def share_ratio(counts):
    # Each role's share of posts after, divided by its share before.
    after = counts["after"].sum()
    before = counts["before"].sum()
    return (after / after.sum()) / (before / before.sum())


def role_change(df, before=(2017, 2022), after=(2023, 2026), reps=1000):
    # 1 means the role moved with the market. The same companies post month
    # after month, so the 95% CI comes from resampling companies, not posts.
    df = df[df["year"].between(before[0], after[1])].copy()
    df["period"] = np.where(df["year"] <= before[1], "before", "after")
    df["company"] = df["company"].fillna(df["post_id"].astype(str))
    counts = pd.crosstab(df["company"], [df["period"], df["jev_role"]])

    rng = np.random.default_rng(386)
    boot = []
    for _ in range(reps):
        resample = counts.sample(len(counts), replace=True, random_state=rng)
        boot.append(share_ratio(resample))
    boot = pd.DataFrame(boot)

    out = pd.DataFrame({
        "before": counts["before"].sum(),
        "after": counts["after"].sum(),
        "ratio": share_ratio(counts),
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


def location(header):
    for place, pattern in LOCATIONS.items():
        if features.mentions(header, pattern):
            return place
    return "other US"


def salary_posts():
    # Posts with a USD salary, in 2026 dollars, with one post per company, role and year
    # so companies that post every month don't count more than once.
    text = pd.read_csv(hn.JOBS_CSV, usecols=["post_id", "header", "text"])
    df = job_posts().merge(text, on="post_id")
    df["salary_usd"] = df["text"].map(features.usd_salary)
    df = df[df["salary_usd"].notna()].copy()
    df["salary_2026usd"] = df["salary_usd"] * CPI[2026] / df["year"].map(CPI)
    df["location"] = df["header"].map(location)
    df["company"] = df["company"].fillna(df["post_id"].astype(str))
    df = df.sort_values("month").drop_duplicates(["company", "jev_role", "year"])
    return df.drop(columns=["header", "text"])


def median_ci(values, n_boot=2000, seed=0):
    rng = np.random.default_rng(seed)
    values = np.asarray(values)
    boots = np.median(rng.choice(values, (n_boot, len(values))), axis=1)
    return np.median(values), *np.percentile(boots, [2.5, 97.5])
