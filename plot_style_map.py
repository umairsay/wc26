"""Draw the team style map used in the README: figures/team_style_map.png"""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm

from build_team_fingerprint import INPUT, ROOT, build_match_level_facets, build_team_scores

OUT = ROOT / "figures" / "team_style_map.png"
INK, MUTED, GRID, SURFACE = "#0b0b0b", "#52514e", "#e1e0d9", "#fcfcfb"
DIVERGING = LinearSegmentedColormap.from_list("xgd", ["#e34948", "#d9d8d3", "#2a78d6"])

# label offsets in points: (x, y, horizontal alignment)
LABELS = {
    "Spain": (9, 3, "left"), "Canada": (9, 0, "left"), "Germany": (9, 0, "left"),
    "Brazil": (9, 1, "left"), "France": (-9, 3, "right"), "Argentina": (9, -4, "left"),
    "Algeria": (9, 3, "left"), "Korea Republic": (9, -9, "left"),
    "Morocco": (0, -12, "center"), "England": (9, 6, "left"), "USA": (-9, -4, "right"),
    "Paraguay": (9, 0, "left"), "Jordan": (9, 0, "left"), "Cabo Verde": (9, -3, "left"),
    "Qatar": (-9, 0, "right"), "Norway": (9, -3, "left"), "Scotland": (9, -5, "left"),
    "Curaçao": (-9, 0, "right"), "Uruguay": (-9, 2, "right"), "Japan": (9, -3, "left"),
}


def main():
    raw = pd.read_csv(INPUT)
    teams = build_team_scores(build_match_level_facets(raw), raw)
    x, y, c = teams["Attacking approach"], teams["Defensive approach"], teams["xg_diff_per_match"]
    limit = c.abs().max()

    plt.rcParams["font.family"] = ["DejaVu Sans"]
    fig, ax = plt.subplots(figsize=(10, 6.6), facecolor=SURFACE)
    ax.set_facecolor(SURFACE)
    ax.axhline(0, color=GRID, lw=1, zorder=1)
    ax.axvline(0, color=GRID, lw=1, zorder=1)
    dots = ax.scatter(x, y, c=c, cmap=DIVERGING, norm=TwoSlopeNorm(0, -limit, limit),
                      s=95, edgecolor=SURFACE, linewidth=1.5, zorder=3)
    for team, (dx, dy, ha) in LABELS.items():
        ax.annotate(team, (x[team], y[team]), xytext=(dx, dy), textcoords="offset points",
                    ha=ha, va="center", fontsize=9, color=INK, zorder=4)

    ax.set_xlabel("←  more transition and counter-attack        more control  →", color=MUTED)
    ax.set_ylabel("←  deeper block        more pressing  →", color=MUTED)
    ax.set_xlim(-4.1, 2.6)
    ax.tick_params(colors=MUTED, length=0, labelsize=8)
    ax.spines[:].set_visible(False)
    bar = fig.colorbar(dots, ax=ax, shrink=0.55, pad=0.02)
    bar.set_label("xG difference per match", color=MUTED)
    bar.outline.set_visible(False)
    bar.ax.tick_params(colors=MUTED, length=0, labelsize=8)
    fig.suptitle("How 48 teams played at the 2026 World Cup", x=0.07, y=0.975, ha="left",
                 fontsize=15, fontweight="bold", color=INK)
    fig.text(0.07, 0.915, "Average style per team across its matches, in z-score units. "
             "Selected teams labelled.", color=MUTED, fontsize=10)
    fig.subplots_adjust(left=0.07, right=1.0, top=0.88, bottom=0.09)
    OUT.parent.mkdir(exist_ok=True)
    fig.savefig(OUT, dpi=160, facecolor=SURFACE)
    print(f"Wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
