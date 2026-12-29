"""What kind of player is he, and who plays like him?

Covers the 597 outfield players with at least 120 minutes. Everything is per 90 minutes
and against players in the same position (defenders, midfielders or forwards), so a
defender is never marked down for not being a striker. The most extreme 2.5% at each end
are pulled in, because a few minutes can make anyone look special.

The roles in roles.csv are part model, part judgement: 284 were placed by an algorithm,
56 by the players they were most like, and 257 by hand.

Usage:  python atlas/players.py pedri    his role, his style and who plays like him
        python atlas/players.py          every player to atlas/players.csv, and the roles to atlas/roles.png
"""

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent / "analysis"))

from common import INK, MUTED, PAPER, flag, load, place, title  # noqa: E402

PLAYER = ["team", "player_number"]
LEAST_MINUTES = 120
ROLES = [  # from the back to the front
    "Stopper", "Libero", "Full-Back", "Wing-Back", "Pivote", "Regista", "Ball-Winning Midfielder",
    "Box-to-Box Midfielder", "Carrilero", "Mezzala", "Trequartista", "Winger", "Inside Forward", "False Nine",
    "Pressing Forward", "Target Man", "Poacher"]
FULL_NAMES = {"VINICIUS JUNIOR": "Vinícius Júnior", "LEE Kangin": "Lee Kangin"}
MORE_OR_LESS = LinearSegmentedColormap.from_list("difference", ["#1f5a9e", "#8fb3d9", "#f3f3f0", "#e58a95", "#b00d25"])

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


def same_scale(style):
    return ((style - style.mean()) / style.std(ddof=0)).fillna(0)


def likeness(style):
    """1 if two players have the same shape of style, 0 if they have nothing in common, -1 if opposite."""
    shape = same_scale(style).to_numpy()
    shape /= np.linalg.norm(shape, axis=1, keepdims=True)
    return pd.DataFrame(shape @ shape.T, style.index, style.index)


def most_alike(player, who, alike, same_position, how_many):
    others = alike[player].drop(player)
    others = others[(who["position"].reindex(others.index) == who["position"][player]) == same_position]
    return others.nlargest(how_many)


def rank_out_of_100(who, style):
    return style.round(10).groupby(who["position"]).rank(pct=True) * 100


def closest_fit(role, who, style, roles, how_many=3, least_minutes=270):
    """The regulars whose style has the closest shape to the average of everyone in the role."""
    style = same_scale(style)
    in_role = roles["role"].reindex(style.index) == role
    average = style[in_role].mean()
    regulars = style[in_role & (who["minutes"] >= least_minutes)]
    fit = (regulars @ average) / np.linalg.norm(regulars, axis=1)
    return fit.nlargest(how_many).index


def draw_roles(who, style, roles):
    average = same_scale(style).groupby(roles["role"].reindex(style.index)).mean().loc[ROLES]
    fig, ax = plt.subplots(figsize=(17, 11.6))
    fig.subplots_adjust(left=0.165, right=0.60, top=0.755, bottom=0.05)
    ax.imshow(average, cmap=MORE_OR_LESS, vmin=-1.2, vmax=1.2, aspect="auto")
    ax.set_xticks(np.arange(-0.5, len(average.columns)), minor=True)
    ax.set_yticks(np.arange(-0.5, len(ROLES)), minor=True)
    ax.grid(which="minor", color=PAPER, linewidth=3)
    ax.tick_params(which="both", length=0)
    ax.xaxis.tick_top()
    ax.set_xticks(range(len(average.columns)), [trait.replace("_", " ") for trait in average.columns], rotation=60,
                  ha="left", fontsize=13, color=MUTED)
    ax.set_yticks(range(len(ROLES)), ROLES, fontsize=14, fontweight="bold", color=INK)
    ax.spines[:].set_visible(False)
    for row, role in enumerate(ROLES):
        for column, player in enumerate(closest_fit(role, who, style, roles)):
            x = 1.045 + column * 0.29
            y = 1 - (row + 0.5) / len(ROLES)
            place(ax, flag(player[0], 19), (x, y), coords="axes fraction")
            name = who["player_name"][player]
            ax.text(x + 0.03, y, FULL_NAMES.get(name, name.split(" ", 1)[-1].title()), transform=ax.transAxes,
                    va="center", fontsize=13, color=INK)
    ax.text(1.06, 1.015, "Closest fit", transform=ax.transAxes, fontsize=14, fontweight="bold", color=INK)
    title(fig, "The 17 roles players had", "Red: more than others in his position. Blue: less.")
    fig.savefig(HERE / "roles.png", dpi=130)


def describe(name, who, style, roles):
    found = who[who["player_name"].str.contains(name, case=False, regex=False)]
    if found.empty:
        sys.exit(f"Nobody called '{name}' played {LEAST_MINUTES} minutes")
    alike, ranks = likeness(style), rank_out_of_100(who, style)
    for player, row in found.iterrows():
        print(f"\n{row['player_name']} ({player[0]}), {row['minutes']} minutes\n"
              f"{' or '.join(roles.loc[player, ['role', 'second_role']].dropna().unique())}\n\nOut of 100, against his position")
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
    draw_roles(who, style, roles)


if __name__ == "__main__":
    main()
