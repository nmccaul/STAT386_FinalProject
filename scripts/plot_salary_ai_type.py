from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from hiring_trends import analysis

OUT_CSV = Path("data/processed/salary_by_ai_type.csv")
OUT_PLACE_CSV = Path("data/processed/salary_by_place.csv")
OUT_PNG = Path("figures/salary_by_ai_type.png")
PERIODS = {"2017–22": (2017, 2022), "2023–26": (2023, 2026)}
TYPES = ["none", "AI product only", "uses AI", "builds AI"]
PLACES = ["SF Bay", "NYC", "Seattle", "remote", "other US", "outside US"]
COLORS = {"2017–22": "#9bbbd9", "2023–26": "#2a6fb0", "none": "#aaaaaa", "builds AI": "#e07b39"}
MIN_POSTS = 20


def median_row(salaries, **labels):
    median, low, high = analysis.median_ci(salaries)
    return {**labels, "posts": len(salaries), "median": median, "low": low, "high": high}


def by_ai_type(df):
    rows = []
    for period, (start, end) in PERIODS.items():
        recent = df[df["year"].between(start, end)]
        for ai_type in TYPES:
            salaries = recent.loc[recent["jev_ai_type"] == ai_type, "salary_2026usd"]
            if len(salaries) >= MIN_POSTS:
                rows.append(median_row(salaries, period=period, ai_type=ai_type))
    return pd.DataFrame(rows)


def by_place(df):
    # Builds AI vs no AI in the same place, since AI jobs are more often in SF.
    recent = df[df["year"] >= 2023]
    rows = []
    for place in ["all"] + PLACES:
        here = recent if place == "all" else recent[recent["location"] == place]
        none = here.loc[here["jev_ai_type"] == "none", "salary_2026usd"]
        builds = here.loc[here["jev_ai_type"] == "builds AI", "salary_2026usd"]
        if len(none) >= MIN_POSTS and len(builds) >= MIN_POSTS:
            rows.append(median_row(none, place=place, ai_type="none"))
            rows.append(median_row(builds, place=place, ai_type="builds AI"))
    return pd.DataFrame(rows)


def dots(ax, df, y_col, order, group_col, legend_loc):
    for i, (group, rows) in enumerate(df.groupby(group_col, sort=False)):
        y = [order.index(v) + (i - 0.5) * 0.25 for v in rows[y_col]]
        ax.errorbar(rows["median"], y, xerr=[rows["median"] - rows["low"], rows["high"] - rows["median"]],
                    fmt="o", color=COLORS[group], capsize=0, label=group)
    ax.set_yticks(range(len(order)), order)
    ax.invert_yaxis()
    ax.xaxis.set_major_formatter(lambda x, _: f"${x / 1000:.0f}k")
    ax.legend(frameon=False, loc=legend_loc)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="x", color="#eeeeee")


def main():
    df = analysis.salary_posts()
    types = by_ai_type(df)
    places = by_place(df)
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    types.round().to_csv(OUT_CSV, index=False)
    places.round().to_csv(OUT_PLACE_CSV, index=False)
    print(types.round().to_string(index=False))

    gap = places.pivot(index="place", columns="ai_type", values="median")
    gap["gap"] = gap["builds AI"] / gap["none"] - 1
    print(gap.round(3).to_string())

    fig, (left, right) = plt.subplots(1, 2, figsize=(11, 4.5))
    dots(left, types, "ai_type", TYPES, "period", "lower left")
    left.set_title("By AI type", loc="left", fontsize=10)
    dots(right, places, "place", list(places["place"].unique()), "ai_type", "lower right")
    right.set_title("Builds AI vs no AI in the same place, 2023–26", loc="left", fontsize=10)
    fig.supxlabel("Median posted salary in 2026 dollars, 95% bootstrap CI", fontsize=10)
    fig.suptitle("Jobs that build AI pay a bit more, partly because more of them are in SF", x=0.01, ha="left", fontsize=12)
    fig.tight_layout()

    OUT_PNG.parent.mkdir(exist_ok=True)
    fig.savefig(OUT_PNG, dpi=200)
    print(f"Saved {OUT_PNG}")


if __name__ == "__main__":
    main()
