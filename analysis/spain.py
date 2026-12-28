"""Spain in all eight matches: who passed to whom, where they had the ball, where they pressed and who did it.

Usage:  python analysis/spain.py
Output: figures/spain.png
"""

from itertools import combinations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap

from common import FIGURES, INK, KEYS, MUTED, flag, load, match_length, place, title
from pitch import GRASS, LENGTH, WIDTH, draw_pitch, formation, heat, pass_links
from pitch import time_on_pitch, when_pressed

MORE_OR_LESS = LinearSegmentedColormap.from_list("difference", ["#1f5a9e", "#8fb3d9", GRASS, "#e58a95", "#b00d25"])
LINES = LinearSegmentedColormap.from_list("lines", ["#1f5a9e", "#7fa6cf", "#b9b8b0", "#dd7480", "#b00d25"])
SIMILAR = (0.0225, 0.045)  # how near two spots on the formation diagram are, up and across, to count as alike
ACCENTS = {"Cubarsi": "Cubarsí", "Simon": "Simón"}
SPREAD = {"Pedri": (1, -6), "Olmo": (1, 4), "Rodri": (-6, 0)}  # metres, so the midfield circles do not overlap


def presses_per_90(players):
    """How often each player closed down an opponent, over the whole tournament."""
    totals = players.groupby("player_number")[["pressing_direct", "pressing_indirect", "minutes_played"]].sum()
    return (totals["pressing_direct"] + totals["pressing_indirect"]) / totals["minutes_played"] * 90


def usual_eleven(players):
    """The eleven who played the most minutes, with a short name and a place on the pitch."""
    starts = players[players["started"]]
    eleven = players.groupby("player_number")["minutes_played"].sum().nlargest(11).index
    spots = formation(starts[starts["player_number"].isin(eleven)])
    last_names = players.groupby("player_number")["player_name"].first().str.split().str[-1].str.title()
    spots["name"] = last_names.replace(ACCENTS)
    for name, (up, right) in SPREAD.items():
        spots.loc[spots["name"] == name, ["x", "y"]] += (up, right)
    return spots


def closeness(spots, spot):
    """How much each spot counts when compared with this one: 1 if identical, fading to 0 further away."""
    return np.exp(-0.5 * (((spots - spot) / SIMILAR) ** 2).sum(axis=1))


def starters():
    players = load("player_matches_clean")
    return players[players["started"]].dropna(subset=["fx", "fy"]).assign(
        presses=lambda row: (row["pressing_direct"] + row["pressing_indirect"]) / row["minutes_played"] * 90)


def usual_presses(eleven):
    """{player: how often other teams' starters in similar spots press, per 90 minutes}."""
    everyone = starters().query("minutes_played >= 45")
    others = everyone[everyone["team"] != "Spain"]
    spots = everyone[everyone["team"] == "Spain"].groupby("player_number")[["fx", "fy"]].mean()
    return {player: np.average(others["presses"], weights=closeness(others[["fx", "fy"]].to_numpy(),
                                                                    spots.loc[player].to_numpy()))
            for player in eleven}


def all_pairs(clock, least_together=30):
    """Every pair of starters in every match: where the two lined up and how often they passed to each other."""
    network = load("passing_network")
    pair = [frozenset(two) for two in zip(network["passer_number"], network["receiver_number"])]
    passes = network.groupby([network["match_id"], network["team"], pair])["passes"].sum().to_dict()
    rows = []
    for (match_id, team), lineup in starters().groupby(KEYS):
        times = clock.loc[(match_id, team)]
        lineup = lineup.sort_values(["fx", "fy"])
        for one, two in combinations(lineup.itertuples(), 2):
            numbers = [one.player_number, two.player_number]
            together = times.loc[numbers, "off"].min() - times.loc[numbers, "on"].max()
            if together >= least_together:
                rows.append((team, frozenset(numbers), together, one.fx, one.fy, two.fx, two.fy,
                             passes.get((match_id, team, frozenset(numbers)), 0) / together * 90))
    return pd.DataFrame(rows, columns=["team", "pair", "together", "fx1", "fy1", "fx2", "fy2", "passes"])


def usual_passes(eleven, clock):
    """{pair: how often other teams' pairs in similar spots pass to each other, per 90 minutes together}."""
    pairs = all_pairs(clock)
    others = pairs[pairs["team"] != "Spain"]
    spain = pairs[(pairs["team"] == "Spain") & pairs["pair"].map(lambda pair: pair <= set(eleven))]
    first, second = others[["fx1", "fy1"]].to_numpy(), others[["fx2", "fy2"]].to_numpy()

    def usual(row):
        one, two = np.array([row.fx1, row.fy1]), np.array([row.fx2, row.fy2])
        alike = closeness(first, one) * closeness(second, two) + closeness(first, two) * closeness(second, one)
        return np.average(others["passes"], weights=alike)

    spain = spain.assign(usual=[usual(row) for row in spain.itertuples()])
    return {pair: np.average(rows["usual"], weights=rows["together"]) for pair, rows in spain.groupby("pair")}


def draw_network(ax, spots, links, usual, fewest=4):
    """Lines as thick as the number of passes, red if that is more than usual for two players in those spots."""
    draw_pitch(ax)
    for pair, passes in sorted(links.items(), key=lambda link: abs(link[1] - usual[link[0]])):
        if passes >= fewest:
            ends = spots.loc[list(pair)]
            ax.plot(ends["y"], ends["x"], color=LINES(0.5 + (passes - usual[pair]) / 24), linewidth=passes * 0.36,
                    alpha=0.95, solid_capstyle="round", zorder=2)
    ax.scatter(spots["y"], spots["x"], s=330, color="white", edgecolor=INK, linewidth=1.6, zorder=4)
    for player in spots.itertuples():
        ax.text(player.y, player.x - 3.6, player.name, ha="center", va="top", fontsize=14, fontweight="bold",
                color=INK, zorder=6, bbox={"facecolor": GRASS, "edgecolor": "none", "alpha": 0.85, "pad": 0.8})


def more_than_average(table):
    """Spain's map minus the average of the other 47 teams, in actions per 90 minutes."""
    length = load("team_matches_clean").groupby("team")["match_id"].apply(lambda ids: match_length(ids).sum())
    per_90 = {team: heat(rows, blur=3.4) * len(rows) / length[team] for team, rows in table.groupby("team")}
    spain = per_90.pop("Spain")
    return spain - np.mean(list(per_90.values()), axis=0)


def draw_difference(ax, table):
    difference = more_than_average(table)
    strongest = np.percentile(np.abs(difference), 99)
    draw_pitch(ax)
    ax.imshow(difference, extent=[0, WIDTH, 0, LENGTH], origin="lower", cmap=MORE_OR_LESS, vmin=-strongest,
              vmax=strongest, interpolation="bilinear", zorder=0.5)
    heights = table.groupby("team")["x"].mean()
    print(f"average height: Spain {heights['Spain']:.1f} m, other teams {heights.drop('Spain').mean():.1f} m, "
          f"rank {heights.rank(ascending=False)['Spain']:.0f} of 48")


def draw_pressers(ax, spots, presses, usual):
    """Eleven circles, sized by how much each player pressed, red if that is more than usual for the spot."""
    draw_pitch(ax)
    for player in spots.itertuples():
        count = presses[player.Index]
        extra = count - usual[player.Index]
        size = max(count * 78, 130)
        fits = count >= 8
        ax.scatter(player.y, player.x, s=size, color=MORE_OR_LESS(0.5 + extra / 50), edgecolor=INK, linewidth=1.6,
                   zorder=4)
        if fits:
            ax.text(player.y, player.x, f"{count:.0f}", ha="center", va="center", fontsize=16, fontweight="bold",
                    color="white" if abs(extra) > 13 else INK, zorder=7)
        # small circles have no room for a number, so it goes after the name, pulled in from the full-backs
        inwards = 0 if fits else 3 * np.sign(WIDTH / 2 - player.y) * (abs(WIDTH / 2 - player.y) > 5)
        ax.text(player.y + inwards, player.x - 0.105 * np.sqrt(size) - 1.4,
                player.name if fits else f"{player.name}  {count:.0f}",
                ha="center", va="top", fontsize=14, fontweight="bold", color=INK, zorder=6)


def main():
    players = load("player_matches_clean").query("team == 'Spain'")
    spots = usual_eleven(players)
    clock = time_on_pitch()
    links = pass_links("Spain", players["match_id"].unique(), list(spots.index), clock)
    normal_passes = usual_passes(spots.index, clock)
    presses, normal_presses = presses_per_90(players), usual_presses(spots.index)
    print(spots.assign(presses=presses, usual=pd.Series(normal_presses))[["name", "presses", "usual"]]
          .sort_values("presses", ascending=False).round(1).to_string(), "\n")
    for pair, passes in sorted(links.items(), key=lambda link: -link[1])[:6]:
        print(f"{' and '.join(spots['name'][list(pair)])}: {passes:.0f} passes, usually {normal_passes[pair]:.0f}")

    fig, axes = plt.subplots(1, 4, figsize=(21, 10.6))
    draw_network(axes[0], spots, links, normal_passes)
    draw_difference(axes[1], when_pressed())
    draw_difference(axes[2], load("pressures"))
    draw_pressers(axes[3], spots, presses, normal_presses)
    captions = (("Passes between players", "Red: more than average. Blue: less"),
                ("Where they had the ball", "Red: more than average. Blue: less"),
                ("Where they pressed", "Red: more than average. Blue: less"),
                ("Pressures by each player", "Per 90. Red: more than average. Blue: less"))
    for ax, (heading, detail) in zip(axes, captions):
        ax.text(0, 114, heading, fontsize=22, fontweight="bold", color=INK)
        ax.text(0, 108.8, detail, fontsize=16, color=MUTED)
    end = title(
        fig,
        "Relentless: Spain's passing, possession and pressing",
        "All eight matches.")
    place(axes[0], flag("Spain", 34), (end + 0.017, 1 - 0.65 / 10.6), coords="figure fraction")
    fig.subplots_adjust(left=0.014, right=0.986, top=0.77, bottom=0.07, wspace=0.06)
    fig.savefig(FIGURES / "spain.png", dpi=130)


if __name__ == "__main__":
    main()
