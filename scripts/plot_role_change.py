from pathlib import Path

import matplotlib.pyplot as plt

from hiring_trends import analysis

OUT_CSV = Path("data/processed/role_change.csv")
OUT_PNG = Path("figures/role_change.png")
APP_CSV = Path("data/app/role_change.csv")


def main():
    change = analysis.role_change(analysis.job_posts())
    change.to_csv(OUT_CSV)
    change.to_csv(APP_CSV)
    print(change.to_string())

    fig, ax = plt.subplots(figsize=(7, 5.5))
    y = range(len(change))
    ax.errorbar(change["ratio"], y, xerr=[change["ratio"] - change["low"], change["high"] - change["ratio"]],
                fmt="o", color="#2a6fb0", ecolor="#9bbbd9", markersize=6, capsize=0)
    ax.axvline(1, color="#888888", linewidth=1)
    ax.set_xscale("log")
    ax.set_xticks([0.5, 1, 2, 4, 8, 16], ["½×", "1×", "2×", "4×", "8×", "16×"], minor=False)
    ax.minorticks_off()
    ax.set_yticks(list(y))
    ax.set_yticklabels(change.index)
    ax.set_xlabel("Share of posts in 2023–26 vs 2017–22 (1× = moved with the market)")
    ax.set_title("AI engineer grew most; data science, frontend and mobile fell most", loc="left", fontsize=11)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="x", color="#eeeeee")
    fig.tight_layout()

    OUT_PNG.parent.mkdir(exist_ok=True)
    fig.savefig(OUT_PNG, dpi=200)
    print(f"Saved {OUT_PNG}")


if __name__ == "__main__":
    main()
