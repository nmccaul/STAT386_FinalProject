from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from hiring_trends import analysis

OUT_CSV = Path("data/processed/salary_by_ai_type.csv")
OUT_PNG = Path("figures/salary_by_ai_type.png")
PERIODS = {"2017–22": (2017, 2022), "2023–26": (2023, 2026)}
TYPES = ["none", "AI product only", "uses AI", "builds AI"]
COLORS = {"2017–22": "#9bbbd9", "2023–26": "#2a6fb0"}
MIN_POSTS = 20


def main():
    df = analysis.salary_posts()
    rows = []
    for period, (start, end) in PERIODS.items():
        recent = df[df["year"].between(start, end)]
        for ai_type in TYPES:
            salaries = recent.loc[recent["jev_ai_type"] == ai_type, "salary_usd"]
            if len(salaries) < MIN_POSTS:
                continue
            median, low, high = analysis.median_ci(salaries)
            rows.append({"period": period, "ai_type": ai_type, "posts": len(salaries),
                         "median": median, "low": low, "high": high})
    out = pd.DataFrame(rows)
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT_CSV, index=False)
    print(out.to_string(index=False))

    fig, ax = plt.subplots(figsize=(7, 4))
    for i, (period, group) in enumerate(out.groupby("period")):
        y = [TYPES.index(t) + (i - 0.5) * 0.25 for t in group["ai_type"]]
        ax.errorbar(group["median"], y, xerr=[group["median"] - group["low"], group["high"] - group["median"]],
                    fmt="o", color=COLORS[period], capsize=0, label=period)
    ax.set_yticks(range(len(TYPES)), TYPES)
    ax.xaxis.set_major_formatter(lambda x, _: f"${x / 1000:.0f}k")
    ax.set_xlabel("Median posted salary (USD), 95% bootstrap CI")
    ax.set_title("Jobs that build AI pay the most, and the gap grew after 2022", loc="left", fontsize=11)
    ax.legend(frameon=False, loc="lower right")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="x", color="#eeeeee")
    fig.tight_layout()

    OUT_PNG.parent.mkdir(exist_ok=True)
    fig.savefig(OUT_PNG, dpi=200)
    print(f"Saved {OUT_PNG}")


if __name__ == "__main__":
    main()
