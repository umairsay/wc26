"""Check the match tables against FIFA's post-match reports, and correct them.

Reads all 104 PDFs from the FIFA Training Centre and pulls out the things that
are drawn as icons or split across a page: goals, own goals, cards,
substitutions and the three-way possession figure.

Usage:  python check_against_reports.py            report any differences
        python check_against_reports.py --write    also correct the tables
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

ROOT = Path(__file__).resolve().parent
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


def read_reports(teams):
    import pymupdf  # only needed here, not to run the analysis

    sides = teams.set_index(["match_id", "is_home"])["team"]
    events, possession = [], []
    for match_id in sorted(teams["match_id"].unique()):
        with pymupdf.open(REPORTS / f"{match_id}.pdf") as pdf:
            for home, shirt, kind, minute, added in read_events(pdf[1]):
                events.append((match_id, sides[match_id, home], shirt, kind, minute, added))
            text = pdf[2].get_text()
        home, contested, away = map(float, re.findall(r"([\d.]+)%", text)[:3])
        possession += [(match_id, sides[match_id, True], home, contested),
                       (match_id, sides[match_id, False], away, contested)]
    return (
        pd.DataFrame(events, columns=KEYS + ["event", "minute", "added_time"]),
        pd.DataFrame(possession, columns=["match_id", "team", "possession_pct",
                                          "contested_possession_pct"]),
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
            old = pd.to_numeric(table[name]).to_numpy(dtype=float)
            differs = ~np.isclose(old, new.to_numpy(dtype=float), equal_nan=True)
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
    events, possession = read_reports(teams)

    possession = teams[["match_id", "team"]].merge(possession, how="left")
    update(TEAMS, possession[["possession_pct", "contested_possession_pct"]],
           {"contested_possession_pct": "possession_pct"}, write)
    update(PLAYERS, player_columns(players, events),
           {"own_goal_minute": "red_card_minute"}, write)
    if write:
        events.to_csv(EVENTS, index=False)


if __name__ == "__main__":
    main()
