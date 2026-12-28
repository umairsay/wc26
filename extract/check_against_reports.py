"""Check the match tables against FIFA's post-match reports, and correct them.

Reads all 104 PDFs from the FIFA Training Centre and pulls out the things that
are drawn as icons or split across a page: goals, own goals, cards,
substitutions, the three-way possession figure, formations and where each
starter is placed on the formation diagram. Also the stadium and kick-off time.

Usage:  python extract/check_against_reports.py            report any differences
        python extract/check_against_reports.py --write    also correct the tables
Input:  FIFA reports, downloaded once to reports/ (about 600 MB, not in the repo)
Output: data/match_events.csv, and corrections to the two match tables
"""

import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote
from urllib.request import urlopen

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
REPORTS = ROOT / "reports"
TEAMS = DATA / "team_matches_clean.csv"
PLAYERS = DATA / "player_matches_clean.csv"
EVENTS = DATA / "match_events.csv"

SITE = "https://www.fifatrainingcentre.com"
HUBS = ["match-report-hub", "match-report-hub-knockout-stage"]
KEYS = ["match_id", "team", "player_number"]

# Round of 32 onwards, matches that went to extra time
EXTRA_TIME = {74, 75, 82, 86, 88, 96, 99, 100, 104}


# ---------- reading the reports ----------

def download_reports():
    REPORTS.mkdir(exist_ok=True)
    links = {}
    for hub in HUBS:
        html = urlopen(f"{SITE}/en/fifa-world-cup-2026/{hub}.php").read().decode()
        for href in re.findall(r'href="([^"]*PMSR-M\d+[^"]*\.pdf)"', html):
            links[int(re.search(r"PMSR-M(\d+)", href).group(1))] = href

    def fetch(item):
        match_id, href = item
        path = REPORTS / f"{match_id}.pdf"
        if not path.exists():
            path.write_bytes(urlopen(SITE + quote(href)).read())

    with ThreadPoolExecutor(6) as pool:
        list(pool.map(fetch, links.items()))


def icon_type(shape):
    """Tell the team-sheet icons apart by colour and number of path segments."""
    box, fill, parts = shape["rect"], shape.get("fill"), len(shape["items"])
    if not fill or not (5 <= box.width <= 12 and box.height <= 12):
        return None
    r, g, b = fill
    if max(fill) < 0.15 and parts > 50:
        return "goal"
    if g > 0.4 and r < 0.3:
        return "sub_on"
    if r > 0.8 and g > 0.6 and b < 0.4:
        return "yellow"
    if r > 0.6 and g < 0.45 and b < 0.45:
        return "red" if parts == 1 else "own_goal" if parts > 50 else "sub_off"
    return None


def read_events(page):
    """Every minute printed on the team sheet, with its icon and shirt number."""
    words = page.get_text("words")
    icons = [(s["rect"], icon_type(s)) for s in page.get_drawings()]
    icons = [(box, kind) for box, kind in icons if kind]
    events = []
    for x0, y0, x1, y1, text, *_ in words:
        minute = re.fullmatch(r"(\d+)(?:\+(\d+))?'", text)
        if not minute:
            continue
        y, home = (y0 + y1) / 2, x0 < page.rect.width / 2
        near = [(x0 - box.x1, kind) for box, kind in icons
                if abs((box.y0 + box.y1) / 2 - y) < 5 and -2 < x0 - box.x1 < 14]
        shirt = [re.sub(r"\D", "", w[4]) for w in words
                 if abs((w[1] + w[3]) / 2 - y) < 4
                 and (w[0] < 75 if home else w[0] > 860)
                 and re.fullmatch(r"([A-Z]{2})?\d{1,2}", w[4])]
        events.append((home, int(shirt[0]), min(near)[1],
                       int(minute.group(1)), int(minute.group(2) or 0)))
    return events


def read_positions(page):
    """Where each starter stands on the formation diagram.

    fx runs from a team's own goal (0) to the other goal (1), fy from its left
    touchline (0) to its right (1). The home team is drawn on the left.
    """
    pitch = next(s["rect"] for s in page.get_drawings()
                 if 280 < s["rect"].width < 287 and 195 < s["rect"].height < 202)
    positions = []
    for x0, y0, x1, y1, text, *_ in page.get_text("words"):
        x, y = (x0 + x1) / 2, (y0 + y1) / 2
        if text.isdigit() and pitch.x0 < x < pitch.x1 and pitch.y0 < y < pitch.y1:
            fx, fy = (x - pitch.x0) / pitch.width, (y - pitch.y0) / pitch.height
            home = fx < 0.5
            if not home:
                fx, fy = 1 - fx, 1 - fy
            positions.append((home, int(text), round(fx, 3), round(fy, 3)))
    return positions


def read_reports(teams):
    import pymupdf  # only needed here, not to run the analysis

    sides = teams.set_index(["match_id", "is_home"])["team"]
    events, positions, matches = [], [], []
    for match_id in sorted(teams["match_id"].unique()):
        with pymupdf.open(REPORTS / f"{match_id}.pdf") as pdf:
            cover = pdf[0].get_text().split("\n")
            for home, *event in read_events(pdf[1]):
                events.append((match_id, sides[match_id, home], *event))
            for home, *position in read_positions(pdf[1]):
                positions.append((match_id, sides[match_id, home], *position))
            formations = re.findall(r"FORMATION ([\d-]+)", pdf[1].get_text())
            home, contested, away = map(float, re.findall(r"([\d.]+)%", pdf[2].get_text())[:3])
        venue, kick_off = cover[4], cover[3].removesuffix(" Kick Off")
        for is_home, formation, possession in zip((True, False), formations, (home, away)):
            matches.append((match_id, sides[match_id, is_home], venue, kick_off, formation,
                            possession, contested))
    return (
        pd.DataFrame(events, columns=KEYS + ["event", "minute", "added_time"]),
        pd.DataFrame(positions, columns=KEYS + ["fx", "fy"]),
        pd.DataFrame(matches, columns=["match_id", "team", "venue", "kick_off", "formation",
                                       "possession_pct", "contested_possession_pct"]),
    )


# ---------- turning events into columns ----------

def player_columns(players, events):
    """Minutes, cards and goals for every row of the player table.

    A full match counts as 90 minutes, or 120 with extra time. Stoppage time is
    not added, because the reports do not say how long it was. Anyone who came on
    in stoppage time gets 1 minute.
    """
    rows = pd.MultiIndex.from_frame(players[KEYS])

    def lookup(kind, how="min"):
        found = events[events["event"] == kind].groupby(KEYS)["minute"].agg(how)
        return found.reindex(rows).to_numpy(dtype=float)

    # the reports show a second yellow as two yellow cards, with no red
    bookings = lookup("yellow", "count")
    red = np.where(bookings == 2, lookup("yellow", "max"), lookup("red"))

    length = np.where(players["match_id"].isin(EXTRA_TIME), 120, 90)
    start = np.where(players["started"], 0, lookup("sub_on"))
    end = np.fmin(np.fmin(lookup("sub_off"), red), length)
    minutes = np.where(np.isnan(start), 0, np.maximum(end - start, 1))

    return pd.DataFrame({
        "minutes_played": minutes.astype(int),
        "yellow_card_minute": lookup("yellow"),
        "red_card_minute": red,
        "own_goal_minute": lookup("own_goal"),
        "goals": np.nan_to_num(lookup("goal", "count")).astype(int),
    }, index=players.index)


def update(path, columns, after, write):
    """Compare columns with the table on disk and, if asked, correct them.

    The file is handled as text so that untouched columns stay byte for byte the same.
    """
    table = pd.read_csv(path, dtype=str, keep_default_na=False)
    for name, new in columns.items():
        if name in table:
            if pd.api.types.is_numeric_dtype(new):
                old = pd.to_numeric(table[name]).to_numpy(dtype=float)
                differs = ~np.isclose(old, new.to_numpy(dtype=float), equal_nan=True)
            else:
                differs = table[name].to_numpy() != new.to_numpy()
            print(f"{path.name}: {name}: {differs.sum()} of {len(table)} rows differ")
        else:
            print(f"{path.name}: {name}: missing")
            table.insert(table.columns.get_loc(after[name]) + 1, name, "")
        table[name] = new.map(lambda v: "" if pd.isna(v) else str(v)).to_numpy()
    if write:
        table.to_csv(path, index=False)


def main():
    write = "--write" in sys.argv
    teams, players = pd.read_csv(TEAMS), pd.read_csv(PLAYERS)
    download_reports()
    events, positions, matches = read_reports(teams)

    matches = teams[["match_id", "team"]].merge(matches, how="left")
    update(TEAMS, matches.drop(columns=["match_id", "team"]),
           {"venue": "date", "kick_off": "venue", "contested_possession_pct": "possession_pct"}, write)
    positions = players[KEYS].merge(positions, how="left", validate="1:1")
    update(PLAYERS, player_columns(players, events).join(positions[["fx", "fy"]]),
           {"own_goal_minute": "red_card_minute"}, write)
    if write:
        events.to_csv(EVENTS, index=False)


if __name__ == "__main__":
    main()
