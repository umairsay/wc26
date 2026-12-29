"""Every team and its players, as lists that open when you click them.

Usage:  python atlas/lookup.py
Output: the part of the main README between the two lookup markers
"""

import re
from urllib.parse import quote

import pandas as pd

from players import HERE, PLAYER, likeness, most_alike, rank_out_of_100, style_of_everyone

README = HERE.parent / "README.md"
START, END = "<!-- lookup start -->", "<!-- lookup end -->"
STANDS_OUT = 75  # out of 100, against others in his position


def tidy(name):
    """FIFA prints surnames in capitals: Marc CUCURELLA becomes Marc Cucurella."""
    name = " ".join(word.title() if word.isupper() else word for word in name.split())
    return re.sub(r"\bMc([A-Z]\w+|[a-z]\w+)", lambda found: "Mc" + found[1].title(), name)


def flag_of(team):
    return f'<img src="data/flags/{quote(team)}.png" width="18" alt="">'


def team_list(team, squad):
    rows = [f"<details><summary>{flag_of(team)} {team}</summary>", "",
            "| Player | Role | Stands out for | Plays like |", "|---|---|---|---|"]
    rows += [f"| {row.player} | {row.role} | {row.best} | {row.like} |" for row in squad.itertuples()]
    return "\n".join([*rows, "", "</details>"])


def main():
    who, style = style_of_everyone()
    roles = pd.read_csv(HERE / "roles.csv").set_index(PLAYER)
    alike, ranks = likeness(style), rank_out_of_100(who, style)
    rows = []
    for player in who.index:
        best = ranks.loc[player].nlargest(3)
        twin = most_alike(player, who, alike, True, 1).index[0]
        rows.append({
            "team": player[0], "minutes": who["minutes"][player], "player": tidy(who["player_name"][player]),
            "role": " or ".join(roles.loc[player, ["role", "second_role"]].dropna().unique()),
            "best": ", ".join(trait.replace("_", " ") for trait in best[best >= STANDS_OUT].index),
            "like": f"{flag_of(twin[0])} {tidy(who['player_name'][twin])}"})
    players = pd.DataFrame(rows).sort_values("minutes", ascending=False, kind="stable")
    lists = "\n".join(team_list(team, squad) for team, squad in players.groupby("team"))
    whole = README.read_text(encoding="utf-8")
    before, rest = whole.split(START)
    after = rest.split(END)[1]
    README.write_text(f"{before}{START}\n{lists}\n{END}{after}", encoding="utf-8")
    print(f"{len(players)} players from {players['team'].nunique()} teams in the README")


if __name__ == "__main__":
    main()
