from pathlib import Path

import matplotlib.pyplot as plt

from hiring_trends import analysis

OUT_PNG = Path("figures/role_lines.png")
HIGHLIGHT = {
    "AI engineer": "#c0504d",
    "ML engineer": "#e39b3a",
    "data scientist": "#2a6fb0",
    "frontend": "#5aa36a",
    "mobile": "#8a6bb8",
}


def main():
    df = analysis.job_posts()
    shares = analysis.shares_by_year(df[df["year"] >= 2015], "jev_role").drop(columns="posts") * 100

    fig, ax = plt.subplots(figsize=(8, 5))
    for role in shares.columns:
        if role not in HIGHLIGHT:
            ax.plot(shares.index, shares[role], color="#dddddd", linewidth=1)
    # Spread the end labels so they don't overlap.
    last = shares.iloc[-1][list(HIGHLIGHT)].sort_values()
    label_y, prev = {}, -1
    for role, y in last.items():
        label_y[role] = prev = max(y, prev + 1.1)
    for role, color in HIGHLIGHT.items():
        ax.plot(shares.index, shares[role], color=color, linewidth=2)
        ax.annotate(role, (shares.index[-1] + 0.15, label_y[role]), va="center", fontsize=9, color=color)
    ax.axvline(2022.9, color="#888888", linestyle="--", linewidth=1)
    ax.set_ylabel("Share of job posts (%)")
    ax.set_xlim(right=shares.index[-1] + 1.6)
    ax.set_xticks(range(2015, 2027, 2))
    ax.set_title("Role share of Who is hiring? posts by year (gray: other roles)", loc="left", fontsize=11)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#eeeeee")
    fig.tight_layout()

    OUT_PNG.parent.mkdir(exist_ok=True)
    fig.savefig(OUT_PNG, dpi=200)
    print(f"Saved {OUT_PNG}")


if __name__ == "__main__":
    main()
