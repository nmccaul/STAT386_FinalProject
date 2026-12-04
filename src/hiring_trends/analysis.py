"""Load the labeled posts and build the summary tables for the analysis."""

import re
from pathlib import Path

import numpy as np
import pandas as pd

from hiring_trends import features, hn, jev

LEVEL_LABELS_CSV = Path("data/labels/openai_labels.csv")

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
    """Get a company name from a post's header line.

    Args:
        header: First line of a post, like "Acme | Backend Engineer | Remote".

    Returns:
        The lowercased first part of the header, or None if it isn't a company name.
    """
    header = str(header).lower().replace("https://", "").replace("http://", "").replace("www.", "")
    key = re.split(r"\||\(| - |,|:", header)[0].strip(" .")
    return None if key in NOT_COMPANIES else key


def job_posts(jobs_csv=hn.JOBS_CSV, labels_csv=jev.LABELS_CSV, level_labels_csv=LEVEL_LABELS_CSV):
    """Load job posts joined with their labels.

    Args:
        jobs_csv: Cleaned posts from scripts/clean_hn_jobs.py.
        labels_csv: Jev labels from scripts/label_all.py.
        level_labels_csv: OpenAI labels from scripts/label_openai.py.

    Returns:
        One row per post with month, year, remote, company, the jev_ columns,
        main_level, hires_entry_level and asks_for_ai_tools.
        Posts Jev marked "not a job post" are dropped.
    """
    posts = pd.read_csv(jobs_csv, usecols=["post_id", "month", "remote", "header"])
    labels = pd.read_csv(labels_csv)
    levels = pd.read_csv(level_labels_csv)
    df = posts.merge(labels, on="post_id").merge(levels, on="post_id")
    df = df[df["jev_role"] != "not a job post"]
    df["year"] = df["month"].str[:4].astype(int)
    df["company"] = df["header"].map(company_key)
    return df.drop(columns="header")


def shares_by_year(df, col):
    """Share of posts in each category of a column, by year.

    Args:
        df: Posts from job_posts().
        col: Column to split by, like "jev_role".

    Returns:
        One row per year with a posts count and the share for each category.
    """
    shares = pd.crosstab(df["year"], df[col], normalize="index").round(3)
    shares.insert(0, "posts", df.groupby("year").size())
    return shares


def share_ratio(counts):
    # Each role's share of posts after, divided by its share before.
    after = counts["after"].sum()
    before = counts["before"].sum()
    return (after / after.sum()) / (before / before.sum())


def role_change(df, before=(2017, 2022), after=(2023, 2026), reps=1000):
    """Compare each role's share of posts after to before.

    The same companies post month after month, so the 95% CI comes from
    resampling companies, not posts.

    Args:
        df: Posts from job_posts().
        before: First and last year of the before period.
        after: First and last year of the after period.
        reps: Number of bootstrap resamples.

    Returns:
        One row per role with post counts, the ratio (1 means it moved with
        the market) and its 95% CI in low and high.
    """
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
    """Share of posts each year that hire at least one intern, new grad or junior.

    Args:
        df: Posts from job_posts().

    Returns:
        A series of shares indexed by year.
    """
    return df.groupby("year")["hires_entry_level"].mean()


def ai_tools_share(df):
    """Share of posts each year that ask candidates to use AI coding tools.

    Args:
        df: Posts from job_posts().

    Returns:
        A series of shares indexed by year. Runs a little high, since some
        AI companies describing their product get counted.
    """
    return df.groupby("year")["asks_for_ai_tools"].mean()


def posts_per_month(df):
    """Average number of posts per monthly thread, by year.

    Args:
        df: Posts from job_posts().

    Returns:
        A series indexed by year.
    """
    return df.groupby("year").size() / df.groupby("year")["month"].nunique()


def claim_talk(path=hn.RAW_DIR / "talk_counts.csv"):
    """Each claim's comments per 100,000 Hacker News items, by year.

    Args:
        path: Monthly comment counts from scripts/collect_hn_talk.py.

    Returns:
        One row per year and one column per claim (AI and juniors, AI replacing
        developers, vibe coding and AI engineers).
    """
    df = pd.read_csv(path)
    df["year"] = df["month"].str[:4].astype(int)
    totals = df.drop(columns="month").groupby("year").sum()
    claims = ["ai_junior", "ai_replace_developers", "vibe_coding", "ai_engineer"]
    return totals[claims].div(totals["hn_items"], axis=0) * 100_000


def location(header):
    """Group a post into a place from its header.

    Args:
        header: First line of a post.

    Returns:
        The first matching place in LOCATIONS, or "other US".
    """
    for place, pattern in LOCATIONS.items():
        if features.mentions(header, pattern):
            return place
    return "other US"


def salary_posts(jobs_csv=hn.JOBS_CSV, labels_csv=jev.LABELS_CSV):
    """Load job posts that list a yearly salary in US dollars.

    Companies that post every month would count many times, so only one post
    per company, role and year is kept.

    Args:
        jobs_csv: Cleaned posts from scripts/clean_hn_jobs.py.
        labels_csv: Jev labels from scripts/label_all.py.

    Returns:
        The job_posts() columns plus salary_usd (middle of the range),
        salary_2026usd (adjusted with CPI) and location.
    """
    text = pd.read_csv(jobs_csv, usecols=["post_id", "header", "text"])
    df = job_posts(jobs_csv, labels_csv).merge(text, on="post_id")
    df["salary_usd"] = df["text"].map(features.usd_salary)
    df = df[df["salary_usd"].notna()].copy()
    df["salary_2026usd"] = df["salary_usd"] * CPI[2026] / df["year"].map(CPI)
    df["location"] = df["header"].map(location)
    df["company"] = df["company"].fillna(df["post_id"].astype(str))
    df = df.sort_values("month").drop_duplicates(["company", "jev_role", "year"])
    return df.drop(columns=["header", "text"])


def median_ci(values, n_boot=2000, seed=0):
    """Median with a 95% bootstrap confidence interval.

    Args:
        values: Numbers to take the median of.
        n_boot: Number of bootstrap resamples.
        seed: Random seed.

    Returns:
        A tuple of (median, low, high).
    """
    rng = np.random.default_rng(seed)
    values = np.asarray(values)
    boots = np.median(rng.choice(values, (n_boot, len(values))), axis=1)
    return np.median(values), *np.percentile(boots, [2.5, 97.5])
