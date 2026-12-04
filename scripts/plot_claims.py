from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from hiring_trends import analysis

OUT_CSV = Path("data/processed/claims_vs_posts.csv")
OUT_PNG = Path("figures/claims_vs_posts.png")
CHATGPT = 2022.9
# Before 2015 many posts say "full time and interns" and Jev labels them intern.
START = 2015
# Most claims have only a few comments a month before 2020.
TALK_START = 2020


def main():
    df = analysis.job_posts()
    df = df[df["year"] >= START]
    talk = analysis.claim_talk().loc[TALK_START:]
    roles = analysis.shares_by_year(df, "jev_role")
    ai_types = analysis.shares_by_year(df, "jev_ai_type")

    # (title, talk column, posts series, posts label)
    panels = [
        ("AI and junior jobs", "ai_junior", analysis.entry_level_share(df) * 100,
         "Entry-level share of posts\nthat state a level (%)"),
        ("AI replacing developers", "ai_replace_developers", analysis.posts_per_month(df),
         "Job posts per month"),
        ("Vibe coding", "vibe_coding", ai_types["uses AI"] * 100,
         "Posts asking for\nAI tool use (%)"),
        ("AI engineers", "ai_engineer", roles["AI engineer"] * 100,
         "AI engineer share\nof posts (%)"),
    ]

    columns = {}
    for _, col, posts, _ in panels:
        columns[f"talk_{col}"] = talk[col]
        columns[f"posts_{col}"] = posts
    table = pd.DataFrame(columns)
    table.round(3).to_csv(OUT_CSV)
    print(table.round(2).to_string())

    fig, axes = plt.subplots(2, 4, figsize=(14, 6), sharex=True)
    for i, (title, col, posts, label) in enumerate(panels):
        top, bottom = axes[0, i], axes[1, i]
        top.plot(talk.index, talk[col], color="#c0504d", marker="o", markersize=3)
        bottom.plot(posts.index, posts, color="#2a6fb0", marker="o", markersize=3)
        top.set_title(title, loc="left", fontsize=11)
        bottom.set_ylabel(label, fontsize=9)
        bottom.set_ylim(bottom=0)
        top.set_ylim(bottom=0)
        for ax in (top, bottom):
            ax.axvline(CHATGPT, color="#888888", linestyle="--", linewidth=1)
            ax.spines[["top", "right"]].set_visible(False)
            ax.grid(axis="y", color="#eeeeee")
            ax.set_xticks(range(START, 2027, 3))
    axes[0, 0].set_ylabel("Comments per\n100,000 HN items", fontsize=9)
    axes[1, 0].axvspan(2019.5, 2020.5, color="#dddddd", zorder=0)
    axes[1, 0].annotate("2020 downturn,\nbefore AI tools", (2020, 2), fontsize=8, ha="center", color="#555555")
    axes[0, 2].annotate("ChatGPT", (CHATGPT, axes[0, 2].get_ylim()[1] * 0.92), xytext=(-4, 0),
                        textcoords="offset points", fontsize=8, ha="right", color="#555555")
    fig.suptitle("What Hacker News says (top) vs what Who is hiring? posts show (bottom)", x=0.01, ha="left")
    fig.tight_layout()

    OUT_PNG.parent.mkdir(exist_ok=True)
    fig.savefig(OUT_PNG, dpi=200)
    print(f"Saved {OUT_PNG}")


if __name__ == "__main__":
    main()
