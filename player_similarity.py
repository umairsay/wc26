"""Find each player's closest statistical matches.

Similarity is the cosine between two players' standardised trait profiles. It
compares the shape of what they do, not how much or how well they do it.
passer_carrier_axis is left out because it is distribution minus carrying, and
including it would count those two traits twice.

Each player gets 10 matches in the same position and 5 "role twins" from other
positions.

Input:  data/player_matches_clean.csv
Output: output/player_similarity.csv
Usage:  python player_similarity.py            rebuild the full table
        python player_similarity.py "PEDRI"    print one player's matches
"""

import sys

import numpy as np
import pandas as pd

from build_player_traits import MATCHES, ROOT, build_traits

OUT = ROOT / "output" / "player_similarity.csv"
N_SAME, N_TWIN = 10, 5


def cosine_matrix(traits):
    cols = [c for c in traits if c.endswith("_z") and c != "passer_carrier_axis_z"]
    x = traits[cols]
    x = ((x - x.mean()) / x.std(ddof=0)).fillna(0).to_numpy()
    x = x / np.linalg.norm(x, axis=1, keepdims=True)
    return x @ x.T


def find_matches(traits):
    sim = cosine_matrix(traits)
    np.fill_diagonal(sim, -np.inf)
    position = traits["position"].to_numpy()
    names, teams = traits["player_name"].to_numpy(), traits["team"].to_numpy()

    rows = []
    for i in range(len(traits)):
        same = position == position[i]
        for label, mask, n in (("same-position", same, N_SAME), ("role-twin", ~same, N_TWIN)):
            scores = np.where(mask, sim[i], -np.inf)
            for rank, j in enumerate(np.argsort(-scores)[:n], start=1):
                rows.append((names[i], teams[i], position[i], label,
                             names[j], teams[j], position[j], rank, sim[i, j]))
    return pd.DataFrame(rows, columns=[
        "player_name", "team", "position", "match_type", "similar_player",
        "similar_team", "similar_position", "similarity_rank", "cosine_similarity",
    ])


def main():
    matches = find_matches(build_traits(pd.read_csv(MATCHES)))
    if len(sys.argv) > 1:
        hit = matches[matches["player_name"].str.contains(sys.argv[1], case=False, regex=False)]
        if hit.empty:
            sys.exit(f"No player with 120+ minutes matches '{sys.argv[1]}'")
        print(hit.drop(columns="position").round(3).to_string(index=False))
        return
    OUT.parent.mkdir(exist_ok=True)
    matches.to_csv(OUT, index=False)
    print(f"Wrote {OUT.relative_to(ROOT)} ({len(matches)} rows)")


if __name__ == "__main__":
    main()
