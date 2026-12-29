"""When every goal of the World Cup was scored.

The curve is goals per minute over all 104 matches, smoothed, so the area under it is
the number of goals. Added time gets its own space after 45 and 90, so a goal in 45+2
does not land on top of one in the 47th minute. The numbers inside it are real counts,
not read off the curve.

The hydration breaks are found in the data: they are the minutes in the middle of each half
when teams almost stop passing into the final third.

Usage:  python analysis/goals.py
Output: figures/goals.png
"""

import matplotlib.pyplot as plt
import numpy as np

from common import FIGURES, INK, KEYS, MUTED, RED, load, title

FIRST_ADDED, SECOND_ADDED = 9, 13  # minutes of space for added time
SMOOTHING = 4                      # minutes each goal is spread over, to either side
CLEAR = 0.08                       # a high or low has to stand out by this much of the tallest to be marked
GOLD = "#96690c"


def place(minute, added=0):
    """Where a minute ends on the line, leaving room for added time."""
    return minute + added + FIRST_ADDED * (minute > 45) + SECOND_ADDED * (minute > 90)


FULL_TIME = place(90) + SECOND_ADDED
END = place(120, added=6)


def minute_at(spot):
    """The minute at a spot on the line, the way it is said: 58 or 90+2."""
    minute = int(spot) + 1
    for last, space in ((45, FIRST_ADDED), (90, SECOND_ADDED)):
        if minute <= last:
            break
        if minute <= last + space:
            return f"{last}+{minute - last}"
        minute -= space
    return str(minute)


def goals():
    """Every goal, who it counted for, and where it goes on the line."""
    events = load("match_events")
    scored = events[events["event"].isin(["goal", "own_goal"])].copy()
    opponent = load("team_matches_clean").set_index(KEYS)["opponent"]
    scored["scored_for"] = [opponent[match, team] if event == "own_goal" else team
                            for match, team, event in zip(scored["match_id"], scored["team"], scored["event"])]
    scored["place"] = place(scored["minute"], scored["added_time"]) - 0.5  # the middle of the minute
    return scored


def goals_per_minute(places, spots, smoothing=SMOOTHING):
    """The curve. Nothing happens before kick-off, so what would spill over the start is folded back."""
    def spread(centres):
        away = (spots[:, None] - np.asarray(centres)) / smoothing
        return np.exp(-away**2 / 2).sum(axis=1) / (smoothing * np.sqrt(2 * np.pi))

    return spread(places) + spread(-np.asarray(places))


def highs_and_lows(curve):
    """Positions where the curve turns, without the small wobbles."""
    rising = np.diff(curve) > 0
    turns = list(np.flatnonzero(rising[1:] != rising[:-1]) + 1)
    while True:
        gaps = np.abs(np.diff(curve[turns]))
        smallest = gaps.argmin()
        if gaps[smallest] > CLEAR * curve.max():
            return turns
        del turns[smallest:smallest + 2]


def hydration_breaks():
    """The first and last minute of the break in each half."""
    passes = load("final_third_by_minute").groupby(["period", "minute"])["distributions"].mean()
    breaks = []
    for period, middle in ((1, slice(15, 40)), (2, slice(60, 85))):
        half = passes[period].loc[middle]
        quiet = half.index[half < half.median() / 2]
        breaks.append((quiet[0], quiet[-1]))
    return breaks


def count_parts(places, breaks):
    """[(start, end, goals)] for each part of the match."""
    first, second = (place(start) - 1 for start, _ in breaks)
    edges = [0, first, 45, 45 + FIRST_ADDED, second, place(90), FULL_TIME, END]
    return [(start, end, int(((places > start) & (places < end)).sum())) for start, end in zip(edges, edges[1:])]


def main():
    scored, breaks = goals(), hydration_breaks()
    spots = np.linspace(0, END, 20 * END + 1)
    curve = goals_per_minute(scored["place"], spots)
    tallest = curve.max()

    fig, ax = plt.subplots(figsize=(14.5, 7.4))
    fig.subplots_adjust(left=0.03, right=0.975, top=0.8, bottom=0.135)
    ax.fill_between(spots, curve, color="#dddcd6", linewidth=0, zorder=2)
    ax.plot(spots, curve, color=INK, linewidth=2.5, zorder=4)
    ax.axhline(0, color=INK, linewidth=1.5, zorder=4)

    def name_part(start, end, words, shade=None):
        if shade:
            ax.axvspan(start, end, color=shade, alpha=0.17, linewidth=0, zorder=3)
        ax.text((start + end) / 2, tallest * 1.28, words, ha="center", va="top", fontsize=12.5, color=MUTED)

    for start, end in breaks:
        name_part(place(start) - 1, place(end), "hydration\nbreak", "#2f6db5")
    name_part(45, 45 + FIRST_ADDED, "added\ntime", "#8a8981")
    name_part(place(90), FULL_TIME, "added\ntime", "#8a8981")
    name_part(FULL_TIME, END, "extra\ntime")

    for start, end, count in count_parts(scored["place"], breaks):
        middle = (start + end) / 2
        # halfway up, so each count sits inside its own area; extra time is too thin for that
        height = tallest * 0.14 if start == FULL_TIME else np.interp(middle, spots, curve) / 2
        ax.text(middle, height, f"{count} goals" if start == 0 else count, ha="center", va="center", fontsize=20,
                style="italic", fontweight="bold", color=GOLD, zorder=6)

    spain = scored.loc[scored["scored_for"] == "Spain", "place"]
    ax.scatter(spain, np.interp(spain, spots, curve), s=105, color=RED, edgecolor="white", linewidth=1.3, zorder=5)

    # only the start, the end and the exact minute of each high and low
    marks = {place(minute): f"{minute}'" for minute in (0, 90, 120)}
    for turn in highs_and_lows(curve):
        minute = minute_at(spots[turn])
        # the dip in first-half added time is only because there is so little of it
        if not minute.startswith("45+") and spots[turn] < FULL_TIME:
            marks[spots[turn]] = f"{minute}'".removeprefix("90")
    print("On the axis:", " ".join(marks[spot] for spot in sorted(marks)))
    ax.set_xticks(list(marks), list(marks.values()))
    for label in ax.get_xticklabels():  # 90' and +2' are too close to both be centred
        if label.get_text() == "90'":
            label.set_horizontalalignment("right")
        elif label.get_text().startswith("+"):
            label.set_horizontalalignment("left")
    ax.tick_params(length=6, width=1.5, color=INK, labelsize=17, labelcolor=INK)
    ax.set(yticks=[], xlim=(-1, END + 1), ylim=(0, tallest * 1.3))
    ax.spines[:].set_visible(False)
    title(fig, f"When all {len(scored)} goals were scored",
          "The higher the curve, the more goals. Red dots: Spain's goals.")
    fig.savefig(FIGURES / "goals.png")


if __name__ == "__main__":
    main()
