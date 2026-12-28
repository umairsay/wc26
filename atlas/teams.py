"""Six style scores for all 48 teams, and a map of how they played.

Each score is worked out per match, against the average of every match at the World
Cup, and then averaged for the team. 0 is average and 1 is one standard deviation above.

    control      possession and pass completion
    access       getting the ball, or asking for it, up front and inside the other team's shape
    penetration  how often a pass breaks the last line
    threat       xG
    attack       control at one end, transitions and counter-attacks at the other
    defence      pressing high at one end, sitting deep at the other

Usage:  python atlas/teams.py
Output: atlas/teams.csv and atlas/teams.png
"""

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.text import Text
from matplotlib.transforms import Bbox

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent / "analysis"))

from common import GREY, INK, KEYS, MUTED, flag, load, place, title  # noqa: E402

SCORES = ["control", "access", "penetration", "threat", "attack", "defence"]


def match_scores():
    """The six scores for every team in every match."""
    matches = load("team_matches_clean").set_index(KEYS)
    rival = [(match_id, opponent) for (match_id, _), opponent in matches["opponent"].items()]
    matches["last_line_per_pass"] = matches["defensive_line_breaks"] / matches["passes"]
    matches["pressures_per_pass"] = matches["def_pressures"] / matches["passes"].reindex(rival).to_numpy()

    def score(*columns):
        values = matches[list(columns)]
        return ((values - values.mean()) / values.std()).mean(axis=1)

    scores = matches[[]].copy()
    scores["control"] = score("possession_pct", "pass_completion_pct")
    scores["access"] = score("receptions_final_third", "offers_made_final_third", "offers_made_inside_shape")
    scores["penetration"] = score("last_line_per_pass")
    scores["threat"] = score("xg")
    scores["attack"] = scores["control"] - score("phase_attacking_transition_pct", "phase_counter_attack_pct")
    high = score("phase_high_press_pct", "phase_high_block_pct", "phase_counter_press_pct", "pressures_per_pass")
    matches["closeness_to_goal"] = -matches["oop_low_block_line_height_m"]
    scores["defence"] = high - score("phase_low_press_pct", "phase_low_block_pct", "closeness_to_goal")
    return scores


def rank_out_of_100(teams):
    return teams.rank(pct=True) * 100


def biggest_swing(matches):
    """How far each team's rank out of 100 can move if you leave out one of its matches."""
    teams = matches.groupby("team").mean()
    swings = {}
    for team, rows in matches.groupby("team"):
        without_one = (rows.sum() - rows) / (len(rows) - 1)
        ranks = np.array([(teams.to_numpy() <= row).mean(axis=0) * 100 for row in without_one.to_numpy()])
        swings[team] = np.ptp(ranks, axis=0).max()
    return swings


# ---------- the map ----------

def make_room(spots, gap):
    """Push flags that would cover each other apart until they only touch."""
    spots = spots.copy()
    for _ in range(300):
        away = spots[:, None] - spots[None]
        distance = np.hypot(away[..., 0], away[..., 1])
        np.fill_diagonal(distance, np.inf)
        overlap = np.clip(gap - distance, 0, None)
        if overlap.max() < 0.5:
            break
        spots += (away / distance[..., None] * overlap[..., None] / 2).sum(axis=1) * 0.5
    return spots


def name_flags(ax, spots, radius):
    """Write each name in the first free space around its flag, crowded flags first."""
    renderer = ax.figure.canvas.get_renderer()
    taken = [Bbox.from_extents(x - radius, y - radius, x + radius, y + radius) for x, y in spots.values()]
    middle = np.median(list(spots.values()), axis=0)
    line = {"arrowstyle": "-", "color": GREY, "linewidth": 0.8, "shrinkB": 9}
    for team in sorted(spots, key=lambda name: np.hypot(*(spots[name] - middle))):
        tried = []
        for distance in (12, 17, 25, 34, 45, 58):
            for angle in np.radians(range(0, 360, 15)):
                right, up = distance * np.cos(angle), distance * np.sin(angle)
                label = ax.annotate(
                    team, spots[team], xycoords="figure pixels", xytext=(right, up), textcoords="offset points",
                    fontsize=10.5, color=INK, zorder=6,
                    ha="left" if right > 1 else "right" if right < -1 else "center",
                    va="center" if abs(up) < 4 else "bottom" if up > 0 else "top",
                    arrowprops=line if distance > 17 else None)
                label.update_positions(renderer)
                box = Text.get_window_extent(label, renderer)
                tried.append((sum(box.padded(3).overlaps(other) for other in taken), distance, len(tried), label, box))
                label.set_visible(False)
        *_, label, box = min(tried, key=lambda option: option[:3])
        for *_, other, _ in tried:
            if other is not label:
                other.remove()
        label.set_visible(True)
        taken.append(box)


def draw(teams):
    fig, ax = plt.subplots(figsize=(13.5, 12), dpi=150)
    fig.subplots_adjust(left=0.05, right=0.98, top=0.9, bottom=0.08)
    ax.axhline(0, color=GREY, linewidth=1, zorder=0)
    ax.axvline(0, color=GREY, linewidth=1, zorder=0)
    ax.set(xlim=(teams["attack"].min() - 0.4, teams["attack"].max() + 0.5),
           ylim=(teams["defence"].min() - 0.2, teams["defence"].max() + 0.2))
    ax.set(xticks=[], yticks=[])
    ax.spines[:].set_visible(False)
    left, right = ax.get_xlim()
    bottom, top = ax.get_ylim()
    words = {"fontsize": 15, "color": MUTED, "ha": "center", "va": "center"}
    for x, text in ((left / 2, "counter-attacks"), (right / 2, "keeps the ball")):
        ax.text(x, bottom, text, **words)
    for y, text in ((bottom / 2, "sits deep"), (top / 2, "presses high")):
        ax.text(left, y, text, rotation=90, **words)
    fig.canvas.draw()
    pixels = fig.dpi / 72
    spots = make_room(ax.transData.transform(teams[["attack", "defence"]].to_numpy()), gap=20 * pixels)
    spots = dict(zip(teams.index, spots))
    for team, spot in spots.items():
        place(ax, flag(team, 19), spot, coords="figure pixels")
    name_flags(ax, spots, radius=9.5 * pixels)
    title(fig, "How all 48 teams played", "The middle is average.")
    fig.savefig(HERE / "teams.png", dpi=fig.dpi)


def main():
    matches = match_scores()
    teams = matches.groupby("team").mean()
    teams.assign(biggest_swing=biggest_swing(matches)).round(3).to_csv(HERE / "teams.csv")
    print(rank_out_of_100(teams).loc[["Spain", "France", "Argentina", "Japan"]].round(0).to_string())
    draw(teams)


if __name__ == "__main__":
    main()
