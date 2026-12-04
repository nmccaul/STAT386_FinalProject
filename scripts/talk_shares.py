from pathlib import Path

import pandas as pd

from hiring_trends import hn

OUT = Path("data/processed/talk_shares.csv")


def main():
    df = pd.read_csv(hn.RAW_DIR / "talk_counts.csv")
    df["year"] = df["month"].str[:4].astype(int)
    totals = df.drop(columns="month").groupby("year").sum()

    shares = totals.drop(columns="hn_items").div(totals["hn_items"], axis=0).mul(100_000).round(1)
    shares.insert(0, "hn_items", totals["hn_items"])
    shares.to_csv(OUT)
    print(shares.to_string())


if __name__ == "__main__":
    main()
