"""Where Spain's opponents had the ball and where they pressed, against Spain and against others.

Usage:  python analysis/pushed_back.py
Output: figures/pushed_back.png
"""

import matplotlib.pyplot as plt
import numpy as np

from common import BLUE, FIGURES, INK, MUTED, RED, load, name_with_flag, title
from pitch import LENGTH, WIDTH, busiest_half, draw_height, draw_pitch, heat, when_pressed
from passing_change import opponents_of

LABEL_GAP = 9.5  # metres two height labels need between them


def draw_area(ax, points, colour):
    """Shade where half of it happened."""
    density = heat(points)
    level = busiest_half(density)
    grid = np.linspace(0, WIDTH, 34), np.linspace(0, LENGTH, 52)
    ax.contourf(*grid, density, levels=[level, 1], colors=[colour], alpha=0.38, zorder=2)
    ax.contour(*grid, density, levels=[level], colors=[colour], linewidths=1.6, zorder=3)


def draw_shift(ax, without, against):
    draw_pitch(ax)
    draw_area(ax, without, BLUE)
    draw_area(ax, against, RED)
    usual, spain = without["x"].mean(), against["x"].mean()
    nudge = max(0, (LABEL_GAP - (usual - spain)) / 2)
    draw_height(ax, usual, BLUE, nudge=nudge)
    draw_height(ax, spain, RED, nudge=-nudge)
    return usual, spain


def main():
    fig, axes = plt.subplots(2, 8, figsize=(18, 9))
    for row, (name, table) in zip(axes, (("with the ball", when_pressed()), ("pressing", load("pressures")))):
        for ax, (match_id, team) in zip(row, opponents_of("Spain")):
            points = table[table["team"] == team]
            met = points["match_id"] == match_id
            usual, spain = draw_shift(ax, points[~met], points[met])
            print(f"{name:14s} {team:14s} {usual:.0f} m against others, {spain:.0f} m against Spain")
    for ax, (_, team) in zip(axes[0], opponents_of("Spain")):
        name_with_flag(ax, team)
    for y, words, detail in ((0.63, "WITH\nTHE BALL", "where they\nhad it"),
                             (0.25, "WITHOUT\nTHE BALL", "where they\npressed")):
        fig.text(0.4 / 18, y + 0.025, words, va="center", fontsize=15, fontweight="bold", color=INK)
        fig.text(0.4 / 18, y - 0.035, detail, va="center", fontsize=13, color=MUTED)
    end = title(
        fig, "Pinned: where Spain's opponents had the ball and pressed",
        "Number: average metres from their own goal.")
    legend = max(0.72, end + 0.015)
    for x, colour, words in ((legend, BLUE, "against others"), (legend + 0.145, RED, "against Spain")):
        fig.text(x, 0.93, "■", fontsize=24, color=colour, va="center")
        fig.text(x + 0.02, 0.931, words, fontsize=17, fontweight="bold", color=INK, va="center")
    fig.subplots_adjust(left=0.085, right=0.985, top=0.81, bottom=0.065, wspace=0.12, hspace=0.05)
    fig.savefig(FIGURES / "pushed_back.png")


if __name__ == "__main__":
    main()
