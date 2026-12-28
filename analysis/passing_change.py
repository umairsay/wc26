"""How the passing between each opponent's starting eleven changed against Spain.

Takes the eleven who started against Spain for each of the eight teams. Works out how
much every pair passed to each other against Spain, subtracts how much they do in all
their other matches, and draws what disappeared and what appeared. Passes are per 90
minutes that both players were on the pitch, and changes of under 4 are not drawn.

Usage:  python analysis/passing_change.py
Output: figures/passing_change.png
"""

from itertools import combinations

import matplotlib.pyplot as plt

from common import BLUE, FIGURES, INK, RED, load, name_with_flag, title
from pitch import draw_links, draw_pitch, formation, pass_links, time_on_pitch


def opponents_of(side):
    """[(match, team)] for everyone this side played, in order."""
    matches = load("team_matches_clean")
    return list(matches.loc[matches["opponent"] == side, ["match_id", "team"]].itertuples(index=False, name=None))


def before_and_after(match_id, team, clock):
    """The same eleven players: their links against others, their links against Spain, and where they lined up."""
    players = load("player_matches_clean").query("team == @team")
    others = [m for m in players["match_id"].unique() if m != match_id]
    starts = players[(players["match_id"] == match_id) & players["started"]]
    eleven = sorted(starts["player_number"])
    return pass_links(team, others, eleven, clock), pass_links(team, [match_id], eleven, clock), formation(starts)


def subtract(without, against):
    """Passes each pair lost and gained, for pairs who played together against others and against Spain."""
    change = {pair: against[pair] - without[pair] for pair in without.keys() & against.keys()}
    lost = {pair: -passes for pair, passes in change.items() if passes < 0}
    gained = {pair: passes for pair, passes in change.items() if passes > 0}
    return lost, gained


def with_keeper(links, spots):
    """Passes to and from the goalkeeper, who is the deepest player on the diagram."""
    return sum(passes for pair, passes in links.items() if spots["x"].idxmin() in pair)


def triangles(team, match_id, clock, passes=6):
    """How many groups of three starters all passed to each other at least this often per 90 minutes."""
    starters = load("player_matches_clean").query("team == @team and match_id == @match_id and started")
    links = pass_links(team, [match_id], sorted(starters["player_number"]), clock)
    return sum(all(links.get(frozenset(pair), 0) >= passes for pair in combinations(three, 2))
               for three in combinations(starters["player_number"], 3))


def triangles_against(side, clock):
    """{team: (average in its matches against others, number against this side)}."""
    matches = load("team_matches_clean")
    counts = {}
    for met, team in opponents_of(side):
        others = matches.loc[(matches["team"] == team) & (matches["match_id"] != met), "match_id"]
        counts[team] = (sum(triangles(team, match, clock) for match in others) / len(others),
                        triangles(team, met, clock))
    return counts


def main():
    clock = time_on_pitch()
    fig, axes = plt.subplots(2, 4, figsize=(14.5, 13))
    print("Passes between the starting eleven, per 90 minutes together")
    for ax, (match_id, team) in zip(axes.flat, opponents_of("Spain")):
        without, against, spots = before_and_after(match_id, team, clock)
        lost, gained = subtract(without, against)
        print(f"{team:14s} lost {sum(lost.values()):4.0f}   gained {sum(gained.values()):3.0f}   "
              f"with the keeper {with_keeper(gained, spots) - with_keeper(lost, spots):+4.0f}")
        draw_pitch(ax)
        draw_links(ax, lost, spots, BLUE, thickness=0.42, alpha=0.38)
        draw_links(ax, gained, spots, RED, thickness=0.42, alpha=0.9)
        ax.scatter(spots["y"], spots["x"], s=85, color="white", edgecolor=INK, linewidth=1.2, zorder=4)
        name_with_flag(ax, team, fontsize=16)
    title(fig, "Desperate: how each team's passing changed against Spain",
          "Blue: fewer passes than against others. Red: more.")
    fig.subplots_adjust(left=0.02, right=0.98, top=0.86, bottom=0.04, wspace=0.05, hspace=0.1)
    fig.savefig(FIGURES / "passing_change.png")

    counts = triangles_against("Spain", clock)
    print("\nPassing triangles")
    for team, (others, spain) in counts.items():
        print(f"{team:14s} {others:4.0f} against others   {spain:2d} against Spain")
    print(f"{'Average':14s} {sum(o for o, _ in counts.values()) / 8:4.0f} against others   "
          f"{sum(s for _, s in counts.values()) / 8:2.0f} against Spain")


if __name__ == "__main__":
    main()
