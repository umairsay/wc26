"""Play the 2026 World Cup again 10,000 times.

A team is more than one number, so each performance is judged on four things that count
the same, all from the 104 matches of this World Cup:
    goals        goals
    chances      xG, shots on target and shots from close range
    territory    passes received in the final third, and lines of defenders broken
    possession   share of the ball

From those, every team gets two ratings, where 1 is average:
    attack   1.5 means it creates 50% more than an average team would
    defence  0.5 means it allows half of what an average team would

A team's expected goals in a match are the average, times its attack, times the
opponent's defence. The score is then drawn at random around that.

Usage:  python analysis/replays.py
        python analysis/replays.py --tune    show how the settings were chosen
Output: output/replays.csv and figures/replays.png
"""

import sys

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from bracket import LATER_ROUNDS, ROUND_OF_32, group_table, place_thirds, rank_group
from common import FIGURES, GREY, INK, KEYS, OUTPUT, RED, flag, load, match_length, place, title

REPLAYS = 10_000
CLOSE = 16.5    # metres from the middle of the goal
CAUTION = 1     # start every team with this many average goals, so a few matches cannot decide a rating
STEADINESS = 5  # how firmly to trust the ratings; at 1 the replays vary far more than real matches do

PILLARS = {
    "goals": ["goals"],
    "chances": ["xg", "shots_on_target", "close_shots"],
    "territory": ["receptions_final_third", "completed_line_breaks", "defensive_line_breaks"],
    "possession": ["possession"],
}
# tried as well, but they made the predictions worse
LEFT_OUT = {
    "off-ball runs": ["runs_in_behind", "runs_between_lines"],
    "pressing": ["balls_won_high"],
}


# ---------- how good is everyone? ----------

def load_matches(pillars=PILLARS):
    """Every performance as one number in goals, "made", with each pillar counting the same."""
    matches = load("team_matches_clean")
    matches = matches.assign(length=match_length(matches["match_id"]))
    shots = load("attempts_at_goal").query("delivery_type != 'Penalty'")
    close = shots[np.hypot(105 - shots["x"], 34 - shots["y"]) <= CLOSE].groupby(KEYS).size()
    won_high = load("ball_wins").query("type == 'forced_turnover' and x > 70").groupby(KEYS).size()
    runs = load("player_matches_clean").groupby(KEYS)[["offer_in_behind", "offer_in_between"]].sum()

    def in_order(table):
        return table.reindex(pd.MultiIndex.from_frame(matches[KEYS]), fill_value=0).to_numpy()

    matches = matches.assign(
        close_shots=in_order(close), balls_won_high=in_order(won_high),
        runs_in_behind=in_order(runs["offer_in_behind"]), runs_between_lines=in_order(runs["offer_in_between"]),
        possession=matches["possession_pct"] * matches["length"])  # a share, so extra time has to be added in

    def in_goals(stat):
        return matches[stat] / matches[stat].mean() * matches["goals"].mean()

    made = sum(sum(in_goals(stat) for stat in stats) / len(stats) for stats in pillars.values()) / len(pillars)
    return matches[["match_id", "round", "team", "opponent", "goals", "length"]].assign(made=made)


def rate_teams(matches):
    """Compare what each team made and allowed with what an average team would have.

    Attack depends on the defences a team faced, and defence on the attacks, so the
    two are worked out in turns until they settle.
    """
    average = matches["made"].sum() / matches["length"].sum()
    ratings = pd.DataFrame({"attack": 1.0, "defence": 1.0}, index=matches["team"].unique())
    made = matches.groupby("team")["made"].sum()
    allowed = matches.groupby("opponent")["made"].sum()
    for _ in range(15):
        par = average * matches["length"] * matches["opponent"].map(ratings["defence"])
        ratings["par_made"] = par.groupby(matches["team"]).sum()
        ratings["attack"] = (made + CAUTION) / (ratings["par_made"] + CAUTION)
        par = average * matches["length"] * matches["team"].map(ratings["attack"])
        ratings["par_allowed"] = par.groupby(matches["opponent"]).sum()
        ratings["defence"] = (allowed + CAUTION) / (ratings["par_allowed"] + CAUTION)
    return average, ratings.assign(made=made, allowed=allowed)


def draw_ratings(ratings, rng):
    """One plausible set of ratings. The fewer matches a team played, the more they vary."""
    def around(made, par):
        return rng.gamma((made + CAUTION) * STEADINESS) / ((par + CAUTION) * STEADINESS)

    return (dict(zip(ratings.index, around(ratings["made"], ratings["par_made"]))),
            dict(zip(ratings.index, around(ratings["allowed"], ratings["par_allowed"]))))


# ---------- play it again ----------

def play_tournament(groups, average, attack, defence, rng):
    """Returns {knockout match: (team, team)} and {knockout match: winner}."""
    def score(team, opponent, length=1):
        return (rng.poisson(average * length * attack[team] * defence[opponent]),
                rng.poisson(average * length * attack[opponent] * defence[team]))

    def knockout(team, opponent):
        for length in (1, 1 / 3):  # 90 minutes, then 30 more
            scored, conceded = score(team, opponent, length)
            if scored != conceded:
                return team if scored > conceded else opponent
        return team if rng.random() < 0.5 else opponent  # penalties

    places, thirds = {}, {}
    for letter, fixtures in groups.items():
        teams = sorted({team for team, _ in fixtures})
        results = [(team, opponent, *score(team, opponent))
                   for team, opponent in fixtures if team < opponent]
        ranking = rank_group(teams, results, rng)
        places |= {f"{place}{letter}": team for place, team in enumerate(ranking, start=1)}
        thirds[letter] = group_table(teams, results)[ranking[2]], rng.random()

    best_eight = sorted(thirds, key=thirds.get, reverse=True)[:8]
    third_in = place_thirds(sorted(best_eight))

    pairs, winners = {}, {}
    for match, (first, second) in ROUND_OF_32.items():
        if match in third_in:
            second = "3" + third_in[match]
        pairs[match] = places[first], places[second]
        winners[match] = knockout(*pairs[match])
    for match, (first, second) in LATER_ROUNDS.items():
        pairs[match] = winners[first], winners[second]
        winners[match] = knockout(*pairs[match])
    return pairs, winners


def replay(matches, replays=REPLAYS, seed=2026):
    rng = np.random.default_rng(seed)
    average, ratings = rate_teams(matches)
    group_stage = matches[matches["round"].str.startswith("Group")]
    groups = {name[-1]: list(zip(rows["team"], rows["opponent"]))
              for name, rows in group_stage.groupby("round")}
    return [play_tournament(groups, average, *draw_ratings(ratings, rng), rng) for _ in range(replays)]


def summarise(history):
    """How often each team reached each stage."""
    stages = {"round of 32": range(73, 89), "round of 16": range(89, 97),
              "quarter-finals": range(97, 101), "semi-finals": (101, 102), "final": (104,)}
    counts = {stage: pd.Series([team for pairs, _ in history for match in ids for team in pairs[match]]).value_counts()
              for stage, ids in stages.items()}
    counts["champions"] = pd.Series([winners[104] for _, winners in history]).value_counts()
    return pd.DataFrame(counts).fillna(0).sort_values(["champions", "final"], ascending=False) / len(history)


# ---------- the chart ----------

def draw_chart(champions):
    """Every team and how many it won, twelve to a column."""
    fig, ax = plt.subplots(figsize=(13, 10.2))
    for position, (team, share) in enumerate(champions.items()):
        column, row = divmod(position, 12)
        x, won = column * 10, round(share * REPLAYS)
        colour = RED if team == "Spain" else INK
        ax.text(x + 2.55, row, f"{won:,}", ha="right", va="center", fontsize=19, fontweight="bold",
                color=colour if won else GREY)
        place(ax, flag(team, 21), (x + 3.25, row))
        ax.text(x + 3.9, row, team.replace("and Herzegovina", "& Herz."), va="center", fontsize=14, color=colour)
        if row:
            ax.plot([x + 0.2, x + 9], [row - 0.5] * 2, color="#e6e5df", linewidth=1)
    ax.set(xlim=(0, 39.5), ylim=(11.6, -0.6))
    ax.axis("off")
    title(fig, "World Cups won by each team in 10,000 simulations",
          "The real groups and bracket, played again.")
    fig.subplots_adjust(left=0.03, right=0.99, top=0.88, bottom=0.05)
    fig.savefig(FIGURES / "replays.png")


# ---------- choosing the settings ----------

def hidden_matches(matches):
    """Hide each match, rate teams from the other 103, and predict its goals."""
    rows = []
    for match_id, hidden in matches.groupby("match_id"):
        average, ratings = rate_teams(matches[matches["match_id"] != match_id])
        attack, defence = ratings.loc[hidden["team"]], ratings.loc[hidden["opponent"]]
        expected = average * hidden["length"].to_numpy() * attack["attack"].to_numpy() * defence["defence"].to_numpy()
        rows.append(pd.DataFrame({"goals": hidden["goals"].to_numpy(), "expected": expected,
                                  "attack_weight": attack["made"].to_numpy() + CAUTION,
                                  "defence_weight": defence["allowed"].to_numpy() + CAUTION}))
    return pd.concat(rows)


def tune():
    global CAUTION
    print("How far off are the predictions for hidden matches? Lower is better.")
    options = [("goals and xG", {"goals": ["goals"], "xG": ["xg"]}),
               ("goals + chances", {name: PILLARS[name] for name in ("goals", "chances")}),
               ("all four pillars", PILLARS)]
    options += [(f"all four + {name}", PILLARS | {name: stats}) for name, stats in LEFT_OUT.items()]
    for label, pillars in options:
        matches = load_matches(pillars)
        errors = []
        for CAUTION in (0.5, 1, 2):
            hidden = hidden_matches(matches)
            errors.append((hidden["expected"] - hidden["goals"] * np.log(hidden["expected"])).mean())
        print(f"{label:25s}", "  ".join(f"{error:.4f}" for error in errors), "  (caution 0.5, 1, 2)")

    CAUTION = 1
    hidden = hidden_matches(load_matches())
    print(f"\nReal goals vary around the prediction by {((hidden['goals'] - hidden['expected']) ** 2).mean():.2f}")
    for steadiness in (1, 2, 3, 5, 8):
        wobble = 1 / hidden["attack_weight"] + 1 / hidden["defence_weight"]
        spread = (hidden["expected"] + hidden["expected"] ** 2 * wobble / steadiness).mean()
        print(f"steadiness {steadiness}: the replays vary by {spread:.2f}")


def main():
    result = summarise(replay(load_matches()))
    OUTPUT.mkdir(exist_ok=True)
    result.to_csv(OUTPUT / "replays.csv", index_label="team")
    draw_chart(result["champions"])
    print((result.head(10) * 100).round(1).to_string())


if __name__ == "__main__":
    tune() if "--tune" in sys.argv else main()
