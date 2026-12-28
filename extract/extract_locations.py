"""Read the pitch maps in FIFA's post-match reports into tables of locations.

The maps are vector drawings, so every dot and arrow has an exact position on
the page. This finds the pitch on each page, reads the marks drawn on it, and
converts them to metres.

Pitch coordinates: 105 x 68. x runs from a team's own goal line (0) to the goal
it attacks (105). y runs from its left touchline (0) to its right (68).

Usage:  python extract/extract_locations.py
Input:  the FIFA reports (downloaded by check_against_reports.py if missing)
Output: location columns in data/attempts_at_goal.csv, and data/pressures.csv, ball_wins.csv,
        crosses.csv, goalkeeper_passes.csv, final_third_by_minute.csv
"""

import re
from math import atan2, degrees
from multiprocessing import Pool

import pandas as pd
import pymupdf

from check_against_reports import DATA, REPORTS, TEAMS, download_reports

SHOTS = DATA / "attempts_at_goal.csv"
PLACE = ["x", "y", "goal_y", "goal_z"]

LENGTH, WIDTH = 105, 68
GOAL_WIDTH, GOAL_HEIGHT = 7.32, 2.44

# legend colours, as printed
WHITE, BLUE, RED = (1.0, 1.0, 1.0), (0.18, 0.3, 1.0), (1.0, 0.0, 0.0)
YELLOW, ORANGE = (0.96, 0.74, 0.0), (1.0, 0.24, 0.0)
PURPLE, LIGHT_BLUE = (0.7, 0.53, 1.0), (0.36, 0.61, 0.84)
PRESSURE_TYPE = {BLUE: "shown_outside", ORANGE: "shown_inside",
                 PURPLE: "neutral", LIGHT_BLUE: "from_behind"}
SHOT_COLOUR = {(0.0, 0.5, 0.0): "goal", LIGHT_BLUE: "on_target", YELLOW: "off_target",
               PURPLE: "blocked", BLUE: "incomplete"}


# ---------- shapes on the page ----------

def colour(value):
    return tuple(round(v, 2) for v in value) if value else None


def centre(shape):
    box = shape["rect"]
    return (box.x0 + box.x1) / 2, (box.y0 + box.y1) / 2


def is_dot(shape, size):
    box = shape["rect"]
    return (shape["type"] == "fs" and shape["items"][0][0] == "c"
            and abs(box.width - size) < 1 and abs(box.height - size) < 1
            and colour(shape["fill"]) != WHITE)


def is_arrowhead(shape):
    return (shape["type"] == "f" and len(shape["items"]) == 4
            and all(item[0] == "l" for item in shape["items"])
            and shape["rect"].width < 12 and colour(shape["fill"]) != WHITE)


def find_pitches(shapes):
    """Outer pitch lines, left to right. All pitches are drawn at the same proportions."""
    boxes = []
    for shape in shapes:
        box = shape["rect"]
        if (shape["type"] == "s" and len(shape["items"]) == 1 and shape["items"][0][0] == "re"
                and colour(shape["color"]) == WHITE and box.width > 150
                and abs(box.height / box.width - 1.43) < 0.02):
            if not any(abs(box.x0 - b.x0) < 2 and abs(box.y0 - b.y0) < 2 for b in boxes):
                boxes.append(box)
    return sorted(boxes, key=lambda b: (b.y0, b.x0))


def to_pitch(point, pitch):
    """Page position to metres. Teams attack towards the top of the page."""
    x = (pitch.y1 - point[1]) / pitch.height * LENGTH
    y = (point[0] - pitch.x0) / pitch.width * WIDTH
    return round(x, 1), round(y, 1)


def on_pitch(point, pitch, slack=6):
    return (pitch.x0 - slack < point[0] < pitch.x1 + slack
            and pitch.y0 - slack < point[1] < pitch.y1 + slack)


# ---------- one function per map ----------

def read_shots(page, shapes, n_shots):
    """Shots are drawn in the order of the shot table, on a pitch and on a goal.

    Blocked shots are missing from the goal map, so there the printed number is
    needed to tell which shot each dot is.
    """
    pitch = find_pitches(shapes)[0]
    frame = next(s["rect"] for s in shapes
                 if s["type"] == "fs" and len(s["items"]) == 1 and s["items"][0][0] == "re"
                 and s["rect"].x0 > 550 and 2.8 < s["rect"].width / s["rect"].height < 3.2)
    dots = [(*centre(s), SHOT_COLOUR[colour(s["fill"])]) for s in shapes if is_dot(s, 11)]
    # the five legend dots are drawn first; shots from a team's own half fall below the map
    pitch_dots = [d for d in dots if d[0] < 430][5:]
    goal_dots = [d for d in dots if d[0] > 430 and d[1] < 245]
    assert len(pitch_dots) == n_shots

    shots = [{"shot_number": i, "map_outcome": kind, **dict(zip("xy", to_pitch((px, py), pitch)))}
             for i, (px, py, kind) in enumerate(pitch_dots, start=1)]
    digits = [(c["c"], (c["bbox"][0] + c["bbox"][2]) / 2, (c["bbox"][1] + c["bbox"][3]) / 2)
              for block in page.get_text("rawdict")["blocks"] for line in block.get("lines", [])
              for span in line["spans"] for c in span["chars"]
              if c["c"].isdigit() and c["bbox"][0] > 430 and 95 < c["bbox"][1] < 245]
    number = 0
    for gx, gy, kind in goal_dots:
        # one digit or two, whichever is a later shot and best centred on the dot
        options = []
        for size in (1, 2):
            value = int("".join(d[0] for d in digits[:size]))
            offset = abs(sum(d[1] for d in digits[:size]) / size - gx)
            if number < value <= n_shots and shots[value - 1]["map_outcome"] == kind and offset < 3:
                options.append((offset, size, value))
        _, size, number = min(options)
        digits = digits[size:]
        shots[number - 1]["goal_y"] = round((gx - (frame.x0 + frame.x1) / 2) / frame.width * GOAL_WIDTH, 2)
        shots[number - 1]["goal_z"] = round(max(frame.y1 - gy, 0) / frame.height * GOAL_HEIGHT, 2)
    assert not digits
    return shots


def read_dots(shapes, pitch, size):
    return [to_pitch(centre(s), pitch) for s in shapes
            if is_dot(s, size) and on_pitch(centre(s), pitch)]


def read_pressures(shapes, pitch):
    rows = []
    for shape in shapes:
        if not is_arrowhead(shape) or not on_pitch(centre(shape), pitch):
            continue
        corner_1, notch, corner_2, tip = [item[1] for item in shape["items"]]
        middle = ((corner_1.x + corner_2.x + 2 * tip.x) / 4, (corner_1.y + corner_2.y + 2 * tip.y) / 4)
        # 0 degrees is towards the opponent's goal, 90 towards the right touchline
        direction = round(degrees(atan2(tip.x - notch.x, notch.y - tip.y)))
        rows.append((*to_pitch(middle, pitch), direction, PRESSURE_TYPE[colour(shape["fill"])]))
    return rows


def read_arrows(shapes, pitch):
    """Long arrows: a line drawn from the start, then an arrowhead whose tip is the end."""
    rows = []
    for line, head in zip(shapes, shapes[1:]):
        if not (line["type"] == "fs" and len(line["items"]) == 1 and line["items"][0][0] == "l"
                and is_arrowhead(head)):
            continue
        start, tip = line["items"][0][1], head["items"][3][1]
        if on_pitch(start, pitch):
            rows.append((*to_pitch(start, pitch), *to_pitch(tip, pitch), colour(line["color"])))
    return rows


def read_final_third(page, shapes):
    """The bar chart on the team sheet: final-third distributions, minute by minute.

    Returns (home, period, minute, count). The chart runs straight through stoppage
    time, so the axis labels are used to work out which period a bar belongs to.
    Minute 48 of period 1 is 45+3; period 2 starts again at 46.
    """
    lines = {round(s["rect"].y0, 1): s["rect"] for s in shapes
             if s["type"] == "s" and s["rect"].width > 200 and s["rect"].height < 1
             and s["rect"].y0 > 370}
    top, bottom = min(lines), max(lines)
    zero, left, right = (top + bottom) / 2, lines[top].x0, lines[top].x1
    words = [w for w in page.get_text("words") if 320 < w[0] < 660 and w[1] > 365]
    peak = max(float(w[4]) for w in words if w[2] < left - 3 and re.fullmatch(r"[\d.]+", w[4]))
    label = {}
    for x0, y0, x1, _, text, *_ in words:
        if x0 > left - 5 and bottom < y0 < bottom + 16:
            for part in re.findall(r"\d+|HT|FT", text):  # close labels are printed as one word
                label[part] = x1 - 5.5 if part in ("HT", "FT") else (x0 + min(x1, x0 + 10.2)) / 2

    # the first minute is bar 0, so minute 15 is bar 14
    step = (label["45"] - label["15"]) / 30

    def bar_number(x):
        return int((x - left) / step)

    second_half = bar_number(label["60"]) - 14
    n_bars = round((right - left) / step)
    full_time = bar_number(label["FT"]) if "FT" in label else n_bars
    starts = [(1, 0, 1), (2, second_half, 46)]
    if "120" in label:
        starts += [(3, full_time, 91), (4, bar_number(label["120"]) - 14, 106)]
    else:
        n_bars = min(n_bars, full_time)

    counts = {}
    for shape in shapes:
        box, fill = shape["rect"], colour(shape["fill"]) if shape["type"] == "f" else None
        if (fill in (ORANGE, PURPLE) and box.width < 4 and left - 1 < box.x0 < right
                and min(abs(box.y1 - zero), abs(box.y0 - zero)) < 0.6):
            value = box.height / (zero - top) * peak
            counts[fill == ORANGE, bar_number((box.x0 + box.x1) / 2)] = round(value)

    rows = []
    for bar in range(n_bars):
        period, first_bar, first_minute = [s for s in starts if s[1] <= bar][-1]
        for home in (True, False):
            rows.append((home, period, first_minute + bar - first_bar, counts.get((home, bar), 0)))
    return rows


# ---------- all matches ----------

def read_match(args):
    match_id, home, away, n_shots = args
    out = {name: [] for name in ("shots", "pressures", "wins", "crosses", "keeper", "final_third")}
    with pymupdf.open(REPORTS / f"{match_id}.pdf") as pdf:
        for number, page in enumerate(pdf):
            title, team, first = (page.get_text().split("\n") + ["", "", ""])[:3]
            key = (match_id, team)
            if number == 1:
                for is_home, *row in read_final_third(page, page.get_drawings()):
                    out["final_third"].append((match_id, home if is_home else away, *row))
            elif title == "Attempts at Goal" and first == "Goal":
                for shot in read_shots(page, page.get_drawings(), n_shots[team]):
                    out["shots"].append({"match_id": match_id, "team": team, **shot})
            elif title == "Defensive Pressure":
                shapes = page.get_drawings()
                for side, pitch in zip((home, away), find_pitches(shapes)):
                    out["pressures"] += [(match_id, side, *row) for row in read_pressures(shapes, pitch)]
            elif title == "Defensive Actions":
                shapes = page.get_drawings()
                for kind, pitch in zip(("forced_turnover", "regain"), find_pitches(shapes)):
                    out["wins"] += [(*key, kind, *xy) for xy in read_dots(shapes, pitch, 9)]
            elif title == "Crosses (Open Play)":
                shapes = page.get_drawings()
                out["crosses"] += [(*key, *row[:4], row[4] == BLUE)
                                   for row in read_arrows(shapes, find_pitches(shapes)[0])]
            elif title == "Goalkeeping Distribution":
                shapes = page.get_drawings()
                kinds = ("kick_from_feet", "kick_from_hands", "throw")
                for kind, pitch in zip(kinds, find_pitches(shapes)):
                    out["keeper"] += [(*key, kind, *row[:4], row[4] == BLUE)
                                      for row in read_arrows(shapes, pitch)]
    return out


def main():
    download_reports()
    teams = pd.read_csv(TEAMS)
    jobs = []
    for match_id, pair in teams.groupby("match_id"):
        home = pair.loc[pair["is_home"], "team"].item()
        away = pair.loc[~pair["is_home"], "team"].item()
        jobs.append((match_id, home, away, dict(zip(pair["team"], pair["shots"]))))
    with Pool() as pool:
        results = pool.map(read_match, jobs, chunksize=4)

    def gather(name, columns=None):
        return pd.DataFrame([row for r in results for row in r[name]], columns=columns)

    key = ["match_id", "team"]
    ends = ["x", "y", "end_x", "end_y", "completed"]
    tables = {
        "pressures.csv": gather("pressures", key + ["x", "y", "direction", "type"]),
        "ball_wins.csv": gather("wins", key + ["type", "x", "y"]),
        "crosses.csv": gather("crosses", key + ends),
        "goalkeeper_passes.csv": gather("keeper", key + ["type"] + ends),
        "final_third_by_minute.csv": gather("final_third", key + ["period", "minute", "distributions"]),
    }

    shots = pd.read_csv(SHOTS)
    shots = shots.drop(columns=[c for c in ("shot_number", *PLACE) if c in shots])
    shots["shot_number"] = shots.groupby(key).cumcount() + 1
    shots = shots.merge(gather("shots")[key + ["shot_number", *PLACE]], how="left",
                        on=key + ["shot_number"], validate="1:1")
    tables[SHOTS.name] = shots

    for name, table in tables.items():
        table.to_csv(DATA / name, index=False)
        print(f"Wrote data/{name} ({len(table)} rows)")


if __name__ == "__main__":
    main()
