"""Everything the pitch charts share: who passed to whom, where things happened, and the pitch itself.

All pitches are 68 metres wide and 105 long, and every team attacks upwards.
"""

import numpy as np
import pandas as pd
from matplotlib.patches import Rectangle

from common import KEYS, load

LENGTH, WIDTH = 105, 68
GRASS, LINES = "#f3f3f0", "#c3c2ba"


# ---------- with and without the ball ----------

def when_pressed():
    """Every pressure from the other side: where a team had the ball when it was closed down.

    FIFA does not publish where a team had the ball the rest of the time, so this is
    the closest thing to a possession map in the reports.
    """
    pressures = load("pressures")
    opponent = load("team_matches_clean").set_index(KEYS)["opponent"]
    on_the_ball = opponent.reindex(pd.MultiIndex.from_frame(pressures[KEYS])).to_numpy()
    return pressures.assign(team=on_the_ball, x=LENGTH - pressures["x"], y=WIDTH - pressures["y"])


def heat(points, blur=4):
    """Share of the points in each 2 metre square, smoothed."""
    counts, _, _ = np.histogram2d(points["x"], points["y"], bins=[52, 34], range=[[0, LENGTH], [0, WIDTH]])
    bell = np.exp(-0.5 * (np.arange(-12, 13) / blur) ** 2)
    for axis in (0, 1):
        counts = np.apply_along_axis(
            lambda line: np.convolve(np.pad(line, 12, mode="reflect"), bell, "valid"), axis, counts)
    return counts / counts.sum()


def busiest_half(density):
    """The level above which the busiest squares hold half of everything."""
    squares = np.sort(density, axis=None)[::-1]
    return squares[np.searchsorted(squares.cumsum(), 0.5)]


# ---------- passing ----------

def time_on_pitch():
    """When each player came on and went off, in every match they played."""
    players = load("player_matches_clean").query("minutes_played > 0").set_index([*KEYS, "player_number"])
    came_on = load("match_events").query("event == 'sub_on'").set_index([*KEYS, "player_number"])["minute"]
    on = came_on.reindex(players.index).where(~players["started"].astype(bool), 0)
    return pd.DataFrame({"on": on, "off": on + players["minutes_played"]}).sort_index()


def pass_links(team, match_ids, eleven, clock, least_together=20):
    """Passes between each pair, both ways, per 90 minutes that the two were on together."""
    network = load("passing_network").query("team == @team")
    passes, together = {}, {}
    for match_id in match_ids:
        times = clock.loc[(match_id, team)]
        here = [number for number in eleven if number in times.index]
        for i, one in enumerate(here):
            for two in here[i + 1:]:
                pair = frozenset((one, two))
                shared = times.loc[[one, two], "off"].min() - times.loc[[one, two], "on"].max()
                together[pair] = together.get(pair, 0) + max(0, shared)
        rows = network[(network["match_id"] == match_id) & network["passer_number"].isin(here)
                       & network["receiver_number"].isin(here)]
        for row in rows.itertuples():
            pair = frozenset((row.passer_number, row.receiver_number))
            passes[pair] = passes.get(pair, 0) + row.passes
    return {pair: passes.get(pair, 0) / minutes * 90
            for pair, minutes in together.items() if minutes >= least_together}


def formation(starts):
    """Where to draw each player: FIFA's formation diagram, stretched to fill the pitch."""
    spot = starts.groupby("player_number")[["fx", "fy"]].mean()
    deepest, highest = spot["fx"].min(), spot["fx"].max()
    return pd.DataFrame({"x": 9 + (spot["fx"] - deepest) / (highest - deepest) * 78, "y": spot["fy"] * WIDTH})


# ---------- drawing ----------

def draw_pitch(ax):
    ax.add_patch(Rectangle((0, 0), WIDTH, LENGTH, facecolor=GRASS, zorder=0))
    lines = {"fill": False, "edgecolor": LINES, "linewidth": 1, "zorder": 1}
    ax.add_patch(Rectangle((0, 0), WIDTH, LENGTH, **lines))
    for goal_line in (0, LENGTH - 16.5):
        ax.add_patch(Rectangle((13.84, goal_line), 40.32, 16.5, **lines))
    ax.plot([0, WIDTH], [LENGTH / 2] * 2, color=LINES, linewidth=1, zorder=1)
    ax.set(xlim=(-1, WIDTH + 1), ylim=(-1, LENGTH + 1), aspect="equal")
    ax.axis("off")


def draw_links(ax, links, spots, colour, thickness, alpha, fewest=4):
    """A line between every pair, as thick as the number of passes."""
    for pair, passes in links.items():
        if passes >= fewest:
            ends = spots.loc[list(pair)]
            ax.plot(ends["y"], ends["x"], color=colour, linewidth=passes * thickness, alpha=alpha,
                    solid_capstyle="round", zorder=2)


def draw_height(ax, metres, colour, nudge=0):
    """A line across the pitch with its height written on it."""
    ax.plot([0, WIDTH], [metres] * 2, color=colour, linewidth=2.7, zorder=4)
    ax.text(WIDTH / 2, metres + nudge, f"{metres:.0f} m", ha="center", va="center", fontsize=14,
            fontweight="bold", color="white", zorder=6,
            bbox={"boxstyle": "round,pad=0.22", "facecolor": colour, "edgecolor": "none"})
