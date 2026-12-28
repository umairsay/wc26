"""What every analysis here shares: the data, per-90 maths, and how charts look."""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.font_manager import fontManager
from matplotlib.offsetbox import AnnotationBbox, HPacker, OffsetImage, TextArea

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
FIGURES = ROOT / "figures"
OUTPUT = ROOT / "output"

EXTRA_TIME = [74, 75, 82, 86, 88, 96, 99, 100, 104]
KEYS = ["match_id", "team"]

RED, BLUE = "#c8102e", "#2f6db5"  # against Spain (or Spain themselves), and against others
GREY, INK, MUTED, PAPER = "#b4b3ac", "#141413", "#5a5953", "#fcfcfb"
FONT = "Inter" if "Inter" in fontManager.get_font_names() else "DejaVu Sans"  # DejaVu comes with matplotlib
plt.rcParams.update({"font.family": FONT, "figure.facecolor": PAPER, "axes.facecolor": PAPER, "savefig.dpi": 150})


def load(name):
    """A table from data/, in the order the matches were played."""
    return pd.read_csv(DATA / f"{name}.csv").sort_values("match_id", kind="stable", ignore_index=True).copy()


def match_length(match_ids):
    """1 for a 90-minute match, 1.33 with extra time."""
    return np.where(np.isin(match_ids, EXTRA_TIME), 120 / 90, 1)


def usual_self(table):
    """Each team's average over all its *other* matches, for every row.

    table has one row per team per match, indexed by match_id and team.
    """
    teams = table.groupby("team")
    return (teams.transform("sum") - table) / (teams.transform("size").to_frame().to_numpy() - 1)


def title(fig, headline, subtitle, source="Source: FIFA match reports."):
    """Write the words around a chart, and return how far across the headline reaches.

    GitHub shrinks every chart to the same width, so the wider the figure, the bigger the words.
    """
    width, height = fig.get_size_inches()
    big, small = min(width / 12, 1.3), width / 12.5
    left = 0.4 / width
    heading = fig.text(left, 1 - 0.5 * big / height, headline, fontsize=20 * big, fontweight="bold", color=INK,
                       va="center")
    fig.text(left, 1 - 0.76 * big / height, subtitle, fontsize=12.5 * small, color=MUTED, va="top", linespacing=1.35)
    fig.text(left, 0.12 / height, source, fontsize=10 * small, color=MUTED, va="bottom", linespacing=1.35)
    return heading.get_window_extent().x1 / fig.bbox.width


def flag(team, size):
    """The team's round flag, this many points wide, with a thin ring so white edges show."""
    picture = plt.imread(DATA / "flags" / f"{team}.png").copy()
    half = len(picture) / 2
    up, across = np.ogrid[:len(picture), :len(picture)]
    from_middle = np.hypot(up + 0.5 - half, across + 0.5 - half)
    ring = (from_middle > half * 0.94) & (from_middle < half * 0.99)
    picture[ring] = (0.55, 0.55, 0.52, 1)
    return OffsetImage(picture, zoom=size / len(picture))


def place(ax, box, xy, align=(0.5, 0.5), coords="data"):
    ax.add_artist(AnnotationBbox(box, xy, xycoords=coords, box_alignment=align, frameon=False, pad=0,
                                 annotation_clip=False, zorder=7))


def name_with_flag(ax, team, fontsize=15):
    """Flag and name together, centred above the chart."""
    short = team.replace("and Herzegovina", "& H.").replace("Republic", "Rep.")
    name = TextArea(short, textprops={"fontsize": fontsize, "fontweight": "bold", "color": INK})
    place(ax, HPacker(children=[flag(team, fontsize * 1.25), name], align="center", pad=0, sep=5),
          (0.5, 1.02), align=(0.5, 0), coords="axes fraction")
