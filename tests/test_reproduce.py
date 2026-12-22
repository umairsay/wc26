"""The published files must be reproducible from the match-level data."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from build_player_traits import MATCHES, build_traits  # noqa: E402
from build_team_fingerprint import (  # noqa: E402
    FACETS, INPUT, build_match_level_facets, build_team_scores,
)
from player_similarity import find_matches  # noqa: E402

DATA = ROOT / "data"


def test_team_fingerprints():
    raw = pd.read_csv(INPUT)
    built = build_team_scores(build_match_level_facets(raw), raw)
    published = pd.read_csv(DATA / "wc26_final_team_fingerprint_handoff.csv").set_index("team")
    assert len(built) == 48
    np.testing.assert_allclose(built[FACETS], published.loc[built.index, FACETS], atol=1e-9)


def test_player_traits():
    built = build_traits(pd.read_csv(MATCHES)).set_index(["team", "player_number"])
    published = pd.read_csv(DATA / "wc26_player_atlas.csv").set_index(["team", "player_number"])
    assert len(built) == len(published) == 606
    # Two percentile columns are left out. Many players share an identical average
    # pitch position; the published file split those ties by floating-point noise,
    # while the code here gives tied players the same rank. Their z-scores match.
    tied = {"advanced_role_axis_pct", "wide_role_axis_pct"}
    cols = [c for c in built if c.endswith(("_z", "_pct")) and c not in tied]
    np.testing.assert_allclose(built[cols], published.loc[built.index, cols], atol=1e-9)


def test_player_similarity():
    keys = ["team", "player_name", "match_type", "similarity_rank"]
    built = find_matches(build_traits(pd.read_csv(MATCHES))).set_index(keys).sort_index()
    published = pd.read_csv(DATA / "wc26_player_similarity.csv").set_index(keys).sort_index()
    assert built.index.equals(published.index)
    assert (built["similar_player"] == published["similar_player"]).all()
    np.testing.assert_allclose(built["cosine_similarity"], published["cosine_similarity"], atol=1e-9)


def test_goals_reconcile():
    """Player goals exclude own goals, so they never exceed the official score."""
    teams = pd.read_csv(INPUT).set_index(["match_id", "team"])["goals"]
    players = pd.read_csv(MATCHES).groupby(["match_id", "team"])["goals"].sum()
    assert (players <= teams.reindex(players.index)).all()
