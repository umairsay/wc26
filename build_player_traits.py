"""Build the player trait scores from match-level data.

Method, for the 597 outfield players with at least 120 minutes:
  1. Sum each action across matches and convert to a per-90 rate.
  2. Within position group (DF / MF / FW), clip each rate at its 2.5th and
     97.5th percentiles, then z-score it.
  3. Average the z-scores that belong to a trait.

Clipping limits the pull of short-minute outliers. Scoring within position means
a defender is compared with defenders, not with strikers.

Input:  data/player_matches_clean.csv
Output: output/player_traits.csv
"""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
MATCHES = ROOT / "data" / "player_matches_clean.csv"
OUT = ROOT / "output" / "player_traits.csv"

MIN_MINUTES = 120
CLIP = 0.025
KEYS = ["team", "player_number"]

# trait -> per-90 rates that are averaged to form it
TRAITS = {
    "distribution": ["passes_attempted"],
    "line_breaking": ["lb_completed", "lb_pass"],
    "carrying": ["ball_progressions", "take_ons"],
    "movement_activity": ["total_offers"],
    "physical_intensity": ["total_distance_m", "high_speed_runs_zone3", "sprints_zone4_5"],
    "front_foot_defending": ["tackles_made", "pressing_direct"],
    "pressing_activity": ["pressing_indirect", "pushing_on_into_pressing"],
    "deep_defending": ["blocks", "clearances"],
    "aerial_presence": ["duels_won_aerial", "possession_contests_won"],
}


def aggregate_players(matches):
    """One row per outfield player: total minutes, per-90 rates, average position."""
    actions = sorted({a for cols in TRAITS.values() for a in cols}
                     | {"offer_in_behind", "offer_in_front"})
    grouped = matches.groupby(KEYS)
    players = grouped.agg(
        player_name=("player_name", "first"),
        position=("position", "first"),
        minutes=("minutes_played", "sum"),
        fx=("fx", "mean"),
    )
    # measured match by match, so a winger who switches sides does not average out as central
    distance_from_middle = (matches["fy"] - 0.5).abs()
    players["width"] = distance_from_middle.groupby([matches[key] for key in KEYS]).mean()
    totals = grouped[actions].sum()
    keep = (players["minutes"] >= MIN_MINUTES) & (players["position"] != "GK")
    players, totals = players[keep], totals[keep]

    rates = totals.div(players["minutes"], axis=0) * 90
    # where a player offers for the ball: share of all offers, not a rate
    for col in ("offer_in_behind", "offer_in_front"):
        rates[f"{col}_share"] = totals[col] / totals["total_offers"]
    rates["advanced"] = players["fx"]
    rates["width"] = players["width"]
    return players, rates


def clipped_z(values, position):
    def score(s):
        s = s.clip(s.quantile(CLIP), s.quantile(1 - CLIP))
        return (s - s.mean()) / s.std(ddof=0)

    return values.groupby(position).transform(score)


def build_traits(matches):
    players, rates = aggregate_players(matches)
    position = players["position"]
    z = rates.apply(lambda col: clipped_z(col, position))

    out = players[["player_name", "position", "minutes"]].copy()
    for trait, cols in TRAITS.items():
        out[f"{trait}_z"] = z[cols].mean(axis=1)

    # style axes: positive and negative ends are different styles, not better/worse
    out["passer_carrier_axis_z"] = out["distribution_z"] - out["carrying_z"]
    out["space_movement_axis_z"] = z["offer_in_behind_share"] - z["offer_in_front_share"]
    # nine players never started, so have no recorded position on the pitch
    out["advanced_role_axis_z"] = z["advanced"]
    out["wide_role_axis_z"] = z["width"]

    for col in [c for c in out if c.endswith("_z")]:
        # round first, so floating-point noise cannot split genuinely tied players
        out[col[:-2] + "_pct"] = out[col].round(10).groupby(out["position"]).rank(pct=True) * 100
    return out.reset_index()


def main():
    OUT.parent.mkdir(exist_ok=True)
    traits = build_traits(pd.read_csv(MATCHES))
    traits.to_csv(OUT, index=False)
    print(f"Wrote {OUT.relative_to(ROOT)} ({len(traits)} players)")


if __name__ == "__main__":
    main()
