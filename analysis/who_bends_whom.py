"""Who has to change when two teams meet?

A coach commits to a style and the other one responds. We cannot see the plans, but
we can see who ended up further from their usual game. Style here is twelve traits,
from pressing height to runs in behind. Each is measured against a team's average
over its other matches, in units of how much that trait varies across the tournament.

Usage:  python analysis/who_bends_whom.py
Output: output/who_bends_whom.csv for all 48 teams
"""

import numpy as np
import pandas as pd

from common import KEYS, OUTPUT, load, usual_self


def styles():
    """One row per team per match, twelve ways of describing how it played."""
    matches = load("team_matches_clean").set_index(KEYS)
    players = load("player_matches_clean").groupby(KEYS).sum(numeric_only=True).reindex(matches.index)
    return pd.DataFrame({
        # with the ball
        "possession": matches["possession_pct"],
        "pass_completion": matches["pass_completion_pct"],
        "long_ball": matches["phase_long_ball_pct"],
        "attacking_transition": matches["phase_attacking_transition_pct"],
        "passes_over_the_top": players["lb_over"] / players["lb_attempted"],
        # off the ball, in possession
        "runs_in_behind": players["offer_in_behind"] / players["total_offers"],
        "runs_between_lines": players["offer_in_between"] / players["total_offers"],
        # without the ball
        "press_height": load("pressures").groupby(KEYS)["x"].mean().reindex(matches.index),
        "line_height": matches["oop_mid_block_line_height_m"],
        "low_block": matches["phase_low_block_pct"],
        "counter_press": matches["phase_counter_press_pct"],
        "direct_pressing": matches["def_pressures_direct"] / matches["def_pressures"],
    }), matches["opponent"]


def moved_from_usual(style):
    """How far each team was from its usual game in each match, all traits together."""
    gap = (style - usual_self(style)) / style.std()
    # a team with three matches has a shakier "usual" than one with eight, so gaps look
    # bigger by chance; this puts them on the same footing
    played = gap.groupby("team").transform("size")
    return np.sqrt((gap**2).mean(axis=1) * (played - 1) / played)


def head_to_head(moved, opponent):
    other = pd.MultiIndex.from_arrays([opponent.index.get_level_values("match_id"), opponent])
    return pd.DataFrame({"opponent": opponent, "team_moved": moved,
                         "opponent_moved": moved.reindex(other).to_numpy()})


def main():
    style, opponent = styles()
    meetings = head_to_head(moved_from_usual(style), opponent)
    meetings["set_the_terms"] = meetings["opponent_moved"] - meetings["team_moved"]
    teams = meetings.groupby("team")[["team_moved", "opponent_moved", "set_the_terms"]].mean()
    teams = teams.sort_values("set_the_terms", ascending=False)
    OUTPUT.mkdir(exist_ok=True)
    teams.round(3).to_csv(OUTPUT / "who_bends_whom.csv")
    print(teams.head(8).round(2).to_string(), "\n")
    print(meetings.xs("Spain", level="team").round(2).to_string())


if __name__ == "__main__":
    main()
