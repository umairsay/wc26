"""When every goal of the World Cup was scored.

One dot per goal, stacked on the minute it went in. Added time gets its own space after
45 and 90, so a goal in 45+2 does not land on top of one in the 47th minute.

Usage:  python analysis/goals.py
Output: figures/goals.png
"""

import matplotlib.pyplot as plt
import numpy as np

from common import FIGURES, INK, KEYS, MUTED, RED, load, title

ADDED = 12  # minutes of space for added time, the most there was before a goal


def goals():
    """Every goal, who it counted for, and where it goes on the line."""
    events = load("match_events")
    scored = events[events["event"].isin(["goal", "own_goal"])].copy()
    opponent = load("team_matches_clean").set_index(KEYS)["opponent"]
    scored["scored_for"] = [opponent[match, team] if event == "own_goal" else team
                            for match, team, event in zip(scored["match_id"], scored["team"], scored["event"])]
    minute = scored["minute"]
    scored["place"] = minute + scored["added_time"] + ADDED * (minute > 45) + ADDED * (minute > 90)
    return scored


def main():
    scored = goals()
    scored["others"] = scored["scored_for"] != "Spain"  # Spain at the bottom of each stack
    scored = scored.sort_values(["place", "others"], kind="stable")
    height = scored.groupby("place").cumcount()
    end = 120 + 2 * ADDED

    fig, ax = plt.subplots(figsize=(14.5, 5.2))
    fig.subplots_adjust(left=0.03, right=0.975, top=0.74, bottom=0.13)
    for start in (45.5, 90.5 + ADDED):
        ax.axvspan(start, start + ADDED, color="#efeee8", linewidth=0, zorder=0)
    ax.plot([0, end + 1], [0, 0], color=INK, linewidth=2, zorder=2)
    ax.scatter(scored["place"], height + 0.75, s=62, linewidth=0, zorder=3,
               color=np.where(scored["others"], "#a9a8a1", RED))
    ticks = {1: "1", 15: "15", 30: "30", 45: "45", 45.5 + ADDED / 2: "added", 60 + ADDED: "60", 75 + ADDED: "75",
             90 + ADDED: "90", 90.5 + ADDED * 1.5: "added", 105 + 2 * ADDED: "105", end: "120"}
    ax.set_xticks(list(ticks), list(ticks.values()))
    ax.set(xlim=(-1, end + 2), ylim=(-0.35, height.max() + 1.4), yticks=[])
    ax.tick_params(length=0, labelsize=14, labelcolor=MUTED)
    ax.spines[:].set_visible(False)
    title(fig, f"When all {len(scored)} goals were scored", "Red: Spain's goals. Grey: everyone else's.")
    fig.savefig(FIGURES / "goals.png")
    print(f"{len(scored)} goals, {(~scored['others']).sum()} of them Spain's")


if __name__ == "__main__":
    main()
