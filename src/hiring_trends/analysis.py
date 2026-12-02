"""Summary tables built from the Jev labels."""

import pandas as pd

from hiring_trends import hn, jev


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
