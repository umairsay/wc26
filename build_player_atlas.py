"""Build the player atlas: one row per player with every rate, trait and match.

Everything measured is rebuilt from match-level data. The role columns are not:
they were partly assigned by hand, so they are read from data/player_roles.csv
and joined on unchanged.

Input:  data/player_matches_clean.csv, data/attempts_at_goal.csv, data/player_roles.csv
Output: output/wc26_player_atlas.csv, output/wc26_player_similarity.csv
        (the published copies live in data/)
"""

import pandas as pd

from build_player_traits import KEYS, MATCHES, ROOT, build_traits
from player_similarity import find_matches

SHOTS = ROOT / "data" / "attempts_at_goal.csv"
ROLES = ROOT / "data" / "player_roles.csv"
OUT_DIR = ROOT / "output"

PER_90 = [
    "passes_attempted", "lb_completed", "lb_pass", "ball_progressions", "take_ons",
    "total_offers", "offers_received", "tackles_made", "pressing_direct",
    "pressing_indirect", "pushing_on_into_pressing", "interceptions", "blocks",
    "clearances", "possession_regains", "duels_won_aerial", "possession_contests_won",
    "high_speed_runs_zone3", "sprints_zone4_5",
]
DEFENDING = ["front_foot_defending", "pressing_activity", "deep_defending", "aerial_presence"]


def add_totals_and_rates(atlas, matches):
    grouped = matches.groupby(KEYS)
    total = grouped.sum(numeric_only=True).reindex(atlas.index)
    atlas["matches"] = grouped.size()  # squads named in, including unused substitutes
    atlas["starts"] = grouped["started"].sum()
    atlas["goals"] = total["goals"].astype(int)

    per_90 = 90 / atlas["minutes"]
    for col in PER_90:
        atlas[f"{col}_p90"] = total[col] * per_90
    atlas["shots_p90"] = total["attempts_at_goal"] * per_90
    atlas["goals_p90"] = total["goals"] * per_90
    atlas["distance_km_p90"] = total["total_distance_m"] / 1000 * per_90

    atlas["pass_completion_pct"] = total["passes_completed"] / total["passes_attempted"] * 100
    atlas["offer_receipt_rate"] = total["offers_received"] / total["total_offers"]
    for where in ("in_front", "in_between", "in_behind"):
        atlas[f"offer_{where}_share"] = total[f"offer_{where}"] / total["total_offers"]
    atlas["fx"], atlas["fy"] = grouped["fx"].mean(), grouped["fy"].mean()
    atlas["spatial_data_available"] = atlas["fx"].notna()
    return atlas


def add_shooting(atlas, shots):
    shots = shots[pd.MultiIndex.from_frame(shots[KEYS]).isin(atlas.index)]
    taken = shots.groupby(KEYS).size().reindex(atlas.index)

    def share(mask):
        return shots[mask].groupby(KEYS).size().reindex(atlas.index, fill_value=0) / taken

    atlas["shot_on_target_rate"] = share(shots["outcome"].str.contains("On Target"))
    atlas["goals_per_shot"] = atlas["goals"] / taken
    for route in ("Pass", "Cross", "Ball Progression", "Corner", "Freekick", "Penalty", "Loose Ball"):
        name = route.lower().replace(" ", "_")
        atlas[f"route_{name}_share"] = share(shots["delivery_type"] == route)
    for part in ("Right Foot", "Left Foot", "Head"):
        name = part.lower().replace(" ", "_")
        atlas[f"body_{name}_share"] = share(shots["body_part"] == part)
    return atlas


def add_summary_percentiles(atlas):
    for col in ("shots_p90", "goals_p90"):
        # round first, so floating-point noise cannot split genuinely tied players
        rank = atlas[col].round(10).groupby(atlas["position"]).rank(pct=True) * 100
        atlas[f"{col}_position_pct"] = rank
    atlas["attacking_threat_pct"] = atlas[["shots_p90_position_pct", "goals_p90_position_pct"]].mean(axis=1)
    atlas["defending_pct"] = atlas[[f"{trait}_pct" for trait in DEFENDING]].mean(axis=1)
    return atlas


def add_similar_players(atlas, similar):
    for match_type, n, name in (("same-position", 3, "similar_player"), ("role-twin", 2, "role_twin")):
        for rank in range(1, n + 1):
            row = similar[(similar["match_type"] == match_type) & (similar["similarity_rank"] == rank)]
            row = row.set_index(["team", "player_name"])
            who = pd.MultiIndex.from_arrays([atlas.index.get_level_values("team"), atlas["player_name"]])
            atlas[f"{name}_{rank}"] = row["similar_player"].reindex(who).to_numpy()
            if name == "similar_player":
                atlas[f"similarity_score_{rank}"] = row["cosine_similarity"].reindex(who).to_numpy()
    atlas["similarity_confidence"] = pd.cut(
        atlas["similarity_score_1"], [-1, 0.65, 0.8, 1.01], right=False,
        labels=["Low", "Moderate", "High"]).astype(str)
    return atlas


def build_atlas(matches, shots, roles):
    traits = build_traits(matches)
    similar = find_matches(traits)
    atlas = add_totals_and_rates(traits.set_index(KEYS), matches)
    atlas = add_shooting(atlas, shots)
    atlas = add_summary_percentiles(atlas)
    atlas = add_similar_players(atlas, similar)
    roles = roles.drop(columns="player_name").set_index(KEYS)
    return atlas.join(roles, how="left", validate="1:1").reset_index(), similar


def main():
    atlas, similar = build_atlas(pd.read_csv(MATCHES), pd.read_csv(SHOTS), pd.read_csv(ROLES))
    OUT_DIR.mkdir(exist_ok=True)
    atlas.to_csv(OUT_DIR / "wc26_player_atlas.csv", index=False)
    similar.to_csv(OUT_DIR / "wc26_player_similarity.csv", index=False)
    print(f"Wrote output/wc26_player_atlas.csv ({len(atlas)} players)")
    print(f"Wrote output/wc26_player_similarity.csv ({len(similar)} rows)")


if __name__ == "__main__":
    main()
