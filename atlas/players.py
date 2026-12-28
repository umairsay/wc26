"""What kind of player is he, and who plays like him?

Covers the 597 outfield players with at least 120 minutes. Everything is per 90 minutes
and against players in the same position (defenders, midfielders or forwards), so a
defender is never marked down for not being a striker. The most extreme 2.5% at each end
are pulled in, because a few minutes can make anyone look special.

The roles in roles.csv are part model, part judgement: 284 were placed by an algorithm,
56 by the players they were most like, and 257 by hand.

Usage:  python atlas/players.py pedri    his role, his style and who plays like him
        python atlas/players.py          every player, to atlas/players.csv
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent / "analysis"))

from common import load  # noqa: E402

PLAYER = ["team", "player_number"]
LEAST_MINUTES = 120

# each trait is the average of these actions
TRAITS = {
    "passing": ["passes_attempted"],
    "line_breaking": ["lb_completed", "lb_pass"],
    "carrying": ["ball_progressions", "take_ons"],
    "showing_for_the_ball": ["total_offers"],
    "running": ["total_distance_m", "high_speed_runs_zone3", "sprints_zone4_5"],
    "front_foot_defending": ["tackles_made", "pressing_direct"],
    "pressing": ["pressing_indirect", "pushing_on_into_pressing"],
    "deep_defending": ["blocks", "clearances"],
    "duels": ["duels_won_aerial", "possession_contests_won"],
}


def style_of_everyone():
    """(who they are, how far each is from the average player in his position on every trait)."""
    matches = load("player_matches_clean")
    matches["width"] = (matches["fy"] - 0.5).abs()
    grouped = matches.groupby(PLAYER)
    who = grouped.agg(player_name=("player_name", "first"), position=("position", "first"),
                      minutes=("minutes_played", "sum"))
    totals = grouped.sum(numeric_only=True)
    keep = (who["minutes"] >= LEAST_MINUTES) & (who["position"] != "GK")
    who, totals = who[keep], totals[keep]

    def against_position(values):
        def standardise(column):
            column = column.clip(column.quantile(0.025), column.quantile(0.975))
            return (column - column.mean()) / column.std(ddof=0)
        return values.groupby(who["position"]).transform(standardise)

    per_90 = totals.div(who["minutes"], axis=0) * 90
    style = pd.DataFrame({trait: against_position(per_90[actions]).mean(axis=1) for trait, actions in TRAITS.items()})
    behind, in_front = (against_position(totals[f"offer_in_{where}"] / totals["total_offers"])
                        for where in ("behind", "front"))
    style["runs_in_behind"] = behind - in_front
    # nine players never started, so there is no place on the diagram for them
    average_place = grouped[["fx", "width"]].mean()[keep]
    style["plays_high"] = against_position(average_place["fx"])
    style["plays_wide"] = against_position(average_place["width"])
    return who, style


def likeness(style):
    """1 if two players have the same shape of style, 0 if they have nothing in common, -1 if opposite."""
    shape = ((style - style.mean()) / style.std(ddof=0)).fillna(0).to_numpy()
    shape /= np.linalg.norm(shape, axis=1, keepdims=True)
    return pd.DataFrame(shape @ shape.T, style.index, style.index)


def most_alike(player, who, alike, same_position, how_many):
    others = alike[player].drop(player)
    others = others[(who["position"].reindex(others.index) == who["position"][player]) == same_position]
    return others.nlargest(how_many)


def rank_out_of_100(who, style):
    return style.round(10).groupby(who["position"]).rank(pct=True) * 100


def describe(name, who, style, roles):
    found = who[who["player_name"].str.contains(name, case=False, regex=False)]
    if found.empty:
        sys.exit(f"Nobody called '{name}' played {LEAST_MINUTES} minutes")
    alike, ranks = likeness(style), rank_out_of_100(who, style)
    for player, row in found.iterrows():
        print(f"\n{row['player_name']} ({player[0]}), {row['minutes']} minutes\n"
              f"{' or '.join(roles.loc[player, ['role', 'second_role']].dropna())}\n\nOut of 100, against his position")
        for trait, rank in ranks.loc[player].dropna().sort_values(ascending=False).items():
            print(f"  {trait.replace('_', ' '):22s}{rank:4.0f}  {'#' * round(rank / 5)}")
        for heading, same_position, how_many in (("Plays like", True, 5),
                                                 ("Plays like, in another position", False, 3)):
            print(f"\n{heading}")
            for other, score in most_alike(player, who, alike, same_position, how_many).items():
                print(f"  {who['player_name'][other]} ({other[0]}), {score:.2f}")


def main():
    who, style = style_of_everyone()
    roles = pd.read_csv(HERE / "roles.csv").set_index(PLAYER)
    if len(sys.argv) > 1:
        describe(" ".join(sys.argv[1:]), who, style, roles)
        return
    alike = likeness(style)
    table = who.join(roles[["role", "second_role"]]).join(rank_out_of_100(who, style).round(0))
    table["plays_like"] = [who["player_name"][most_alike(player, who, alike, True, 1).index[0]] for player in who.index]
    table.to_csv(HERE / "players.csv")
    print(f"{len(table)} players in atlas/players.csv")


if __name__ == "__main__":
    main()
