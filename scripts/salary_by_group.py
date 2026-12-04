from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from hiring_trends import analysis

OUT_CSV = Path("data/processed/salary_by_group.csv")
OUT_PNG = Path("figures/salary_by_group.png")
MIN_POSTS = 20


def median_table(df, group):
    medians = df.pivot_table(index=group, columns="jev_ai_type", values="salary_2026usd", aggfunc="median")
    counts = df.pivot_table(index=group, columns="jev_ai_type", values="salary_2026usd", aggfunc="size")
    medians = medians[counts >= MIN_POSTS][["none", "builds AI"]].dropna()
    return medians.rename_axis("group")


def main():
    df = analysis.salary_posts()
    df = df[df["year"].between(2023, 2026)]
    groups = ["jev_seniority", "jev_role", "location"]
    table = pd.concat([median_table(df, group) for group in groups])
    table = table.drop(["unspecified", "other"])
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(OUT_CSV)
    print(table.to_string())

    ax = table.plot.barh(color=["#9bbbd9", "#2a6fb0"], figsize=(7, 5))
    ax.xaxis.set_major_formatter(lambda x, _: f"${x / 1000:.0f}k")
    ax.set_xlabel("Median posted salary in 2026 dollars, 2023–26")
    ax.set_ylabel(None)
    ax.set_title("Jobs that build AI pay a bit more at the same level, role or place", loc="left", fontsize=11)
    ax.legend(frameon=False, loc="upper left", bbox_to_anchor=(1, 1))
    ax.spines[["top", "right"]].set_visible(False)
    plt.tight_layout()

    OUT_PNG.parent.mkdir(exist_ok=True)
    plt.savefig(OUT_PNG, dpi=200)
    print(f"Saved {OUT_PNG}")


if __name__ == "__main__":
    main()
