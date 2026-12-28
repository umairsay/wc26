"""Save each team's round flag from the match reports.

Usage:  python extract/extract_flags.py
Output: data/flags/, one picture per team
"""

import pandas as pd
import pymupdf

from check_against_reports import DATA, REPORTS, TEAMS, download_reports

FLAGS = DATA / "flags"
TEAM_SHEET = 1  # second page: home flag in the top left corner, away flag in the top right


def corner_flags(page):
    """The two big flags at the top of the page, home then away."""
    found = []
    for image, mask, *_ in page.get_images(full=True):
        for place in page.get_image_rects(image):
            if place.y0 < 70 and 30 < place.width < 40:
                found.append((place.x0, image, mask))
    return [(image, mask) for _, image, mask in sorted(found)]


def save_flag(pdf, image, mask, path):
    colour = pymupdf.Pixmap(pdf, image)
    pymupdf.Pixmap(colour, pymupdf.Pixmap(pdf, mask)).save(path)


def main():
    download_reports()
    FLAGS.mkdir(exist_ok=True)
    sides = pd.read_csv(TEAMS).drop_duplicates("team")
    for row in sides.itertuples():
        with pymupdf.open(REPORTS / f"{row.match_id}.pdf") as pdf:
            page = pdf[TEAM_SHEET]
            names = page.get_text().split("\n")[1:3]
            flags = corner_flags(page)
            assert len(flags) == 2 and row.team in names, (row.team, names)
            save_flag(pdf, *flags[names.index(row.team)], FLAGS / f"{row.team}.png")
    print(f"{len(sides)} flags saved")


if __name__ == "__main__":
    main()
