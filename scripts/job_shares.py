from pathlib import Path

from hiring_trends import analysis

OUT_DIR = Path("data/processed")


def main():
    df = analysis.job_posts()
    for name in ["role", "seniority", "ai_type"]:
        out = OUT_DIR / f"{name}_shares.csv"
        analysis.shares_by_year(df, f"jev_{name}").to_csv(out)
        print(f"Saved {out}")


if __name__ == "__main__":
    main()
