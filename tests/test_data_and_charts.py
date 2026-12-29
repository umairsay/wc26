"""Checks on the data, and on the numbers behind the charts."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / folder) for folder in ("extract", "analysis", "atlas")]

from ball_by_team import more_than_average  # noqa: E402
from spain import presses_per_90, usual_eleven, usual_passes, usual_presses  # noqa: E402
from common import load, usual_self  # noqa: E402
from goals import END, count_parts, goals, goals_per_minute, hydration_breaks  # noqa: E402
from how_spain_won import against, how_teams_played  # noqa: E402
from pitch import pass_links, time_on_pitch, when_pressed  # noqa: E402
from passing_change import before_and_after, opponents_of, subtract, triangles_against, with_keeper  # noqa: E402
from who_bends_whom import head_to_head, moved_from_usual, styles  # noqa: E402
import players as atlas_players  # noqa: E402
import teams as atlas_teams  # noqa: E402
from bracket import LATER_ROUNDS, place_thirds  # noqa: E402
from replays import (  # noqa: E402
    load_matches, replay, summarise,
)
from check_against_reports import EVENTS, EXTRA_TIME, player_columns  # noqa: E402

DATA = ROOT / "data"
PLAYERS, SHOTS, TEAMS = (DATA / f"{name}.csv" for name in
                         ("player_matches_clean", "attempts_at_goal", "team_matches_clean"))


def test_players_match_the_reports():
    """Minutes, cards and goals follow from the events printed on the team sheets."""
    players = pd.read_csv(PLAYERS)
    expected = player_columns(players, pd.read_csv(EVENTS))
    pd.testing.assert_frame_equal(players[expected.columns], expected, check_dtype=False)


def test_minutes_add_up():
    """No team plays more than 11 full matches' worth, give or take stoppage-time subs."""
    minutes = pd.read_csv(PLAYERS).groupby(["match_id", "team"])["minutes_played"].sum()
    length = np.where(minutes.index.get_level_values("match_id").isin(EXTRA_TIME), 120, 90)
    assert (minutes <= 11 * length + 6).all()


def test_goals_reconcile():
    """Goals by a team's players, plus opponents' own goals, equal the score."""
    teams = pd.read_csv(TEAMS)
    players = pd.read_csv(PLAYERS)
    keys = ["match_id", "team"]
    scored = players.groupby(keys)["goals"].sum()
    own = players.groupby(keys)["own_goal_minute"].count()
    total = (scored.reindex(pd.MultiIndex.from_frame(teams[keys])).to_numpy()
             + own.reindex(pd.MultiIndex.from_frame(teams[["match_id", "opponent"]])).to_numpy())
    assert (total == teams["goals"]).all()


def test_possession_adds_up():
    matches = pd.read_csv(TEAMS).groupby("match_id")
    total = matches["possession_pct"].sum() + matches["contested_possession_pct"].first()
    assert total.between(99.8, 100.2).all()


def test_pressures_match_the_totals():
    keys = ["match_id", "team"]
    teams = pd.read_csv(TEAMS).set_index(keys)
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
    starters = pd.read_csv(PLAYERS).dropna(subset=["fy"])
    keepers = starters[starters["position"] == "GK"]
    assert keepers["fy"].between(0.49, 0.51).all()
    left = (0.5 - starters.loc[starters["fy"] < 0.4, "fy"]).mean()
    right = (starters.loc[starters["fy"] > 0.6, "fy"] - 0.5).mean()
    assert abs(left - right) < 0.02


def test_every_opponent_created_less_against_spain():
    played, opponent = how_teams_played()
    usual, spain = against("Spain", played, opponent)
    assert len(spain) == 8
    for drop in ("xg", "close_shots", "ball_height", "press_height"):
        assert (spain[drop] < usual[drop]).all(), drop


def test_every_eleven_passed_less_against_spain():
    clock = time_on_pitch()
    more_with_keeper = 0
    for match_id, team in opponents_of("Spain"):
        without, against, spots = before_and_after(match_id, team, clock)
        lost, gained = subtract(without, against)
        assert sum(gained.values()) < sum(lost.values()), team
        more_with_keeper += with_keeper(gained, spots) > with_keeper(lost, spots)
    assert more_with_keeper == 6


def test_pass_links_count_every_pass_between_the_two():
    """Rodri and Laporte both played all of the final, so their rate can be worked out by hand."""
    network = load("passing_network").query("match_id == 104 and team == 'Spain'")
    pair = {16, 14}
    passes = network[network["passer_number"].isin(pair) & network["receiver_number"].isin(pair)]["passes"].sum()
    clock = time_on_pitch()
    shared = clock.loc[(104, "Spain")].loc[[16, 14]]
    minutes = shared["off"].min() - shared["on"].max()
    assert pass_links("Spain", [104], [14, 16], clock)[frozenset(pair)] == passes / minutes * 90


def test_player_pressures_match_the_team():
    keys = ["match_id", "team"]
    players = load("player_matches_clean").groupby(keys)[["pressing_direct", "pressing_indirect"]].sum().sum(axis=1)
    teams = load("team_matches_clean").set_index(keys)["def_pressures"]
    assert (players.reindex(teams.index) == teams).all()


def test_who_pressed_most_for_spain():
    players = load("player_matches_clean").query("team == 'Spain'")
    eleven = usual_eleven(players)
    assert len(eleven) == 11
    top_three = presses_per_90(players).loc[eleven.index].nlargest(3).index
    assert set(eleven.loc[top_three, "name"]) == {"Olmo", "Pedri", "Oyarzabal"}


def test_usual_self_leaves_out_the_match_itself():
    index = pd.MultiIndex.from_tuples([(1, "A"), (2, "A"), (3, "A")], names=["match_id", "team"])
    assert usual_self(pd.DataFrame({"x": [1.0, 2, 6]}, index))["x"].tolist() == [4, 3.5, 1.5]


def test_who_moved_further_is_the_same_from_both_sides():
    style, opponent = styles()
    meetings = head_to_head(moved_from_usual(style), opponent)
    assert meetings.loc[(104, "Spain"), "opponent_moved"] == meetings.loc[(104, "Argentina"), "team_moved"]
    assert meetings.loc[(104, "Argentina"), "team_moved"] > meetings.loc[(104, "Spain"), "team_moved"]
    assert meetings.loc[(101, "Spain"), "team_moved"] > meetings.loc[(101, "France"), "team_moved"]


def test_replays_follow_the_real_format():
    matches = pd.read_csv(TEAMS)
    share = summarise(replay(load_matches(), replays=40))
    totals = share.sum().round(6).tolist()
    assert totals == [32, 16, 8, 4, 2, 1]
    # the real quarter-finals onwards were played by the teams this bracket sends there
    played = matches.groupby("match_id")["team"].agg(set)
    for match_id, (first, second) in LATER_ROUNDS.items():
        a, b = played[match_id]
        assert {a, b} <= played[first] | played[second]
        assert len({a, b} & played[first]) == 1


def test_third_placed_teams_always_fit():
    from itertools import combinations
    assert all(place_thirds(list(groups)) for groups in combinations("ABCDEFGHIJKL", 8))


def test_every_team_has_a_flag():
    flags = {path.stem for path in (DATA / "flags").glob("*.png")}
    assert flags == set(load("team_matches_clean")["team"])


def test_differences_from_the_average_team_cancel_out():
    extra = more_than_average(when_pressed())
    assert len(extra) == 48
    np.testing.assert_allclose(sum(extra.values()), 0, atol=1e-12)


def test_replay_ratings_are_in_goals():
    """The four pillars are blended on the scale of goals, so the average performance is the average score."""
    matches = load_matches()
    assert np.isclose(matches["made"].mean(), matches["goals"].mean())
    assert (matches["made"] > 0).all()


def test_triangles_fell_apart_against_spain():
    counts = triangles_against("Spain", time_on_pitch())
    others, spain = zip(*counts.values())
    assert round(sum(others) / 8) == 24 and round(sum(spain) / 8) == 9
    assert [team for team, (before, after) in counts.items() if after > before] == ["Saudi Arabia"]


def test_spain_against_players_in_similar_spots():
    players = load("player_matches_clean").query("team == 'Spain'")
    eleven, clock = usual_eleven(players), time_on_pitch()
    number = {name: player for player, name in eleven["name"].items()}
    links = pass_links("Spain", players["match_id"].unique(), list(eleven.index), clock)
    passes, presses = usual_passes(eleven.index, clock), usual_presses(eleven.index)
    for one, two in (("Rodri", "Pedri"), ("Yamal", "Porro")):
        pair = frozenset((number[one], number[two]))
        assert links[pair] > 2 * passes[pair]
    assert presses_per_90(players)[number["Olmo"]] > 1.5 * presses[number["Olmo"]]


def test_atlas_covers_everyone():
    who, style = atlas_players.style_of_everyone()
    roles = pd.read_csv(ROOT / "atlas" / "roles.csv").set_index(atlas_players.PLAYER)
    assert len(who) == 597 and set(who.index) == set(roles.index) and roles["role"].nunique() == 17
    # everyone is measured against his position, so each position averages zero
    np.testing.assert_allclose(style["passing"].groupby(who["position"]).mean(), 0, atol=1e-9)


def test_atlas_puts_spain_top():
    teams = atlas_teams.match_scores().groupby("team").mean()
    assert len(teams) == 48
    assert (teams[["control", "access", "threat"]].idxmax() == "Spain").all()


def test_goals_on_the_timeline_match_the_scores():
    counted = goals().groupby(["match_id", "scored_for"]).size()
    real = load("team_matches_clean").set_index(["match_id", "team"])["goals"]
    assert (counted.reindex(real.index, fill_value=0) == real).all()


def test_goals_curve_holds_every_goal():
    """The area under the curve is the number of goals, and so are the counts along the bottom."""
    places = goals()["place"]
    spots = np.linspace(0, END, 20 * END + 1)
    curve = goals_per_minute(places, spots)
    area = ((curve[1:] + curve[:-1]) / 2 * np.diff(spots)).sum()
    assert abs(area - len(places)) < 1.5
    assert sum(count for *_, count in count_parts(places, hydration_breaks())) == len(places) == 308


def test_hydration_breaks_are_where_fifa_puts_them():
    """Three minutes, starting 22 minutes into each half."""
    assert hydration_breaks() == [(23, 25), (68, 70)]
