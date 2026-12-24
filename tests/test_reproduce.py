"""The published files must be reproducible from the match-level data."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from build_player_atlas import ROLES, SHOTS, build_atlas  # noqa: E402
from build_player_traits import MATCHES, build_traits  # noqa: E402
from build_team_fingerprint import (  # noqa: E402
    FACETS, INPUT, build_match_level_facets, build_team_scores,
)
from check_against_reports import EVENTS, EXTRA_TIME, player_columns  # noqa: E402
from player_similarity import find_matches  # noqa: E402

DATA = ROOT / "data"


def test_team_fingerprints():
    raw = pd.read_csv(INPUT)
    built = build_team_scores(build_match_level_facets(raw), raw)
    published = pd.read_csv(DATA / "wc26_final_team_fingerprint_handoff.csv").set_index("team")
    assert len(built) == 48
    np.testing.assert_allclose(built[FACETS], published.loc[built.index, FACETS], atol=1e-9)


def test_player_atlas():
    built, _ = build_atlas(pd.read_csv(MATCHES), pd.read_csv(SHOTS), pd.read_csv(ROLES))
    published = pd.read_csv(DATA / "wc26_player_atlas.csv")
    assert len(built) == 597
    pd.testing.assert_frame_equal(built, published, check_dtype=False, atol=1e-9)


def test_player_similarity():
    keys = ["team", "player_name", "match_type", "similarity_rank"]
    built = find_matches(build_traits(pd.read_csv(MATCHES))).set_index(keys).sort_index()
    published = pd.read_csv(DATA / "wc26_player_similarity.csv").set_index(keys).sort_index()
    assert built.index.equals(published.index)
    assert (built["similar_player"] == published["similar_player"]).all()
    np.testing.assert_allclose(built["cosine_similarity"], published["cosine_similarity"], atol=1e-9)


def test_players_match_the_reports():
    """Minutes, cards and goals follow from the events printed on the team sheets."""
    players = pd.read_csv(MATCHES)
    expected = player_columns(players, pd.read_csv(EVENTS))
    pd.testing.assert_frame_equal(players[expected.columns], expected, check_dtype=False)


def test_minutes_add_up():
    """No team plays more than 11 full matches' worth, give or take stoppage-time subs."""
    minutes = pd.read_csv(MATCHES).groupby(["match_id", "team"])["minutes_played"].sum()
    length = np.where(minutes.index.get_level_values("match_id").isin(EXTRA_TIME), 120, 90)
    assert (minutes <= 11 * length + 6).all()


def test_goals_reconcile():
    """Goals by a team's players, plus opponents' own goals, equal the score."""
    teams = pd.read_csv(INPUT)
    players = pd.read_csv(MATCHES)
    keys = ["match_id", "team"]
    scored = players.groupby(keys)["goals"].sum()
    own = players.groupby(keys)["own_goal_minute"].count()
    total = (scored.reindex(pd.MultiIndex.from_frame(teams[keys])).to_numpy()
             + own.reindex(pd.MultiIndex.from_frame(teams[["match_id", "opponent"]])).to_numpy())
    assert (total == teams["goals"]).all()


def test_possession_adds_up():
    matches = pd.read_csv(INPUT).groupby("match_id")
    total = matches["possession_pct"].sum() + matches["contested_possession_pct"].first()
    assert total.between(99.8, 100.2).all()


def test_pressures_match_the_totals():
    keys = ["match_id", "team"]
    teams = pd.read_csv(INPUT).set_index(keys)
    pressures = pd.read_csv(DATA / "pressures.csv")
    count = pressures.groupby(keys + ["type"]).size().unstack(fill_value=0).loc[teams.index]
    assert (count.sum(axis=1) == teams["def_pressures"]).all()
    assert (count["shown_inside"] == teams["pressing_direction_inside"]).all()
    assert (count["shown_outside"] == teams["pressing_direction_outside"]).all()


def test_shots_land_where_the_outcome_says():
    shots = pd.read_csv(SHOTS).dropna(subset=["goal_y"])
    in_goal = shots["goal_y"].abs().le(3.8) & shots["goal_z"].le(2.6)
    assert in_goal[shots["outcome"].isin(["On Target - Goal", "On Target - Saved"])].all()
    # a ball just past the post can sit within a few centimetres of it
    well_inside = shots["goal_y"].abs().lt(3.5) & shots["goal_z"].lt(2.3)
    assert not well_inside[shots["outcome"] == "Off Target"].any()


def test_penalties_are_taken_from_the_spot():
    shots = pd.read_csv(SHOTS)
    penalties = shots[shots["delivery_type"] == "Penalty"]
    assert penalties["x"].between(93, 95).all() and penalties["y"].between(32, 36).all()


def test_pitch_positions_are_centred():
    """A keeper stands in the middle, and left and right come out equally wide."""
    starters = pd.read_csv(MATCHES).dropna(subset=["fy"])
    keepers = starters[starters["position"] == "GK"]
    assert keepers["fy"].between(0.49, 0.51).all()
    left = (0.5 - starters.loc[starters["fy"] < 0.4, "fy"]).mean()
    right = (starters.loc[starters["fy"] > 0.6, "fy"] - 0.5).mean()
    assert abs(left - right) < 0.02
