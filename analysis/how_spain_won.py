"""The proof: did Spain really stop teams from being themselves?

Takes the eight teams Spain faced and compares how they played against Spain with
how they usually play, meaning their average over all their other matches.

Could that be luck? Every opponent had several matches. If Spain were nothing
special, the Spain match would look like any other. So pick one match per opponent
at random, 20,000 times, and count how often the drop is as big as the real one.

Is it only possession? A team without the ball creates less against anyone. So work
out how much of each drop in xG having less of the ball would explain, take that
away, and see whether Spain still come first of the 48 teams.

Usage:  python analysis/how_spain_won.py
Output: output/how_spain_won.csv, output/threat_removed.csv
"""

import numpy as np
import pandas as pd

from common import KEYS, OUTPUT, load, match_length, usual_self
from pitch import when_pressed

CLOSE = 16.5  # metres from the middle of the goal
DRAWS = 20_000


def how_teams_played():
    """One row per team per match."""
    matches = load("team_matches_clean").set_index(KEYS)
    shots = load("attempts_at_goal")
    distance = np.hypot(105 - shots["x"], 34 - shots["y"])
    close = shots[(distance <= CLOSE) & (shots["delivery_type"] != "Penalty")].groupby(KEYS).size()
    length = match_length(matches.index.get_level_values("match_id"))
    played = pd.DataFrame({
        "xg": matches["xg"] / length,
        "close_shots": close.reindex(matches.index, fill_value=0) / length,
        "ball_height": when_pressed().groupby(KEYS)["x"].mean().reindex(matches.index),
        "press_height": load("pressures").groupby(KEYS)["x"].mean().reindex(matches.index),
        "long_ball": matches["phase_long_ball_pct"],
    })
    return played, matches["opponent"]


def against(side, played, opponent):
    """How this side's opponents usually play, and how they played against it."""
    faced = opponent == side
    return usual_self(played)[faced], played[faced]


def chance_of_shift(side, played, opponent, rng):
    """How often a random match per opponent shows a shift at least as big."""
    shift = played - usual_self(played)
    real = shift[opponent == side].mean()
    faced = opponent[opponent == side].index.get_level_values("team")
    random = np.zeros((DRAWS, len(played.columns)))
    for team in faced:
        rows = shift.xs(team, level="team").to_numpy()
        random += rows[rng.integers(len(rows), size=DRAWS)] / len(faced)
    return pd.Series((np.abs(random) >= np.abs(real.to_numpy())).mean(axis=0), played.columns)


def threat_removed(played, opponent):
    """How far each of the 48 teams cut its opponents' xG, before and after allowing for possession."""
    possession = load("team_matches_clean").set_index(KEYS)[["possession_pct"]]
    less_ball = (possession - usual_self(possession))["possession_pct"]
    drop = (played - usual_self(played))["xg"]
    slope, _ = np.polyfit(less_ball, drop, 1)
    drops = pd.DataFrame({"xg_change": drop, "beyond_possession": drop - slope * less_ball})
    return drops.groupby(opponent).mean().sort_values("xg_change")


def main():
    played, opponent = how_teams_played()
    usual, spain = against("Spain", played, opponent)
    result = pd.DataFrame({"usually": usual.mean(), "against Spain": spain.mean(),
                           "chance": chance_of_shift("Spain", played, opponent, np.random.default_rng(2026))})
    OUTPUT.mkdir(exist_ok=True)
    result.round(4).to_csv(OUTPUT / "how_spain_won.csv")
    print(result.round(4).to_string())
    teams = threat_removed(played, opponent)
    teams.round(3).to_csv(OUTPUT / "threat_removed.csv", index_label="team")
    print("\nBiggest drop in opponents' xG per 90")
    print(teams.assign(rank_beyond_possession=teams["beyond_possession"].rank().astype(int)).head(5).round(2).to_string())


if __name__ == "__main__":
    main()
