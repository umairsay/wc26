"""Where each of the 48 teams had the ball more than the average team.

Each map shows how a team's moments on the ball under pressure are spread over the pitch,
so having the ball a lot does not make a map darker. The average counts all 48 teams the same.

Usage:  python analysis/ball_by_team.py
Output: figures/ball_by_team.png
"""

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap

from common import FIGURES, name_with_flag, title
from pitch import GRASS, LENGTH, WIDTH, draw_pitch, heat, when_pressed

SHADES = LinearSegmentedColormap.from_list("more", [GRASS, "#f6c98f", "#e8862a", "#8f3f05"])


def more_than_average(points):
    """{team: how much more than the average team it had the ball in each square}."""
    maps = {team: heat(rows, blur=3.6) for team, rows in points.groupby("team")}
    average = np.mean(list(maps.values()), axis=0)
    return {team: density - average for team, density in maps.items()}


def main():
    points = when_pressed()
    extra = more_than_average(points)
    highest_first = points.groupby("team")["x"].mean().sort_values(ascending=False).index
    distance = {team: np.abs(difference).sum() / 2 for team, difference in extra.items()}
    print("Closest to average:", ", ".join(sorted(distance, key=distance.get)[:3]))
    print("Furthest from it:  ", ", ".join(sorted(distance, key=distance.get)[:-4:-1]))

    darkest = np.percentile(np.abs(list(extra.values())), 99)
    fig, axes = plt.subplots(4, 12, figsize=(19, 12.2))
    for ax, team in zip(axes.flat, highest_first):
        draw_pitch(ax)
        ax.imshow(np.clip(extra[team], 0, None), extent=[0, WIDTH, 0, LENGTH], origin="lower", cmap=SHADES,
                  vmin=0, vmax=darkest, interpolation="bilinear", zorder=0.5)
        name_with_flag(ax, team, fontsize=11.5)
    title(fig, "Identity: where each team had the ball more than the average team",
          "Darker: more.")
    fig.subplots_adjust(left=0.02, right=0.985, top=0.855, bottom=0.05, wspace=0.1, hspace=0.16)
    fig.savefig(FIGURES / "ball_by_team.png", dpi=130)


if __name__ == "__main__":
    main()
