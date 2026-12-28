"""The rules of the 2026 World Cup: group tables, tie-breakers and the bracket."""

# 1C = winner of group C, 2F = runner-up of group F, 3ABCDF = a third-placed team from one of those
ROUND_OF_32 = {
    73: ("2A", "2B"), 74: ("1E", "3ABCDF"), 75: ("1F", "2C"), 76: ("1C", "2F"),
    77: ("1I", "3CDFGH"), 78: ("2E", "2I"), 79: ("1A", "3CEFHI"), 80: ("1L", "3EHIJK"),
    81: ("1D", "3BEFIJ"), 82: ("1G", "3AEHIJ"), 83: ("2K", "2L"), 84: ("1H", "2J"),
    85: ("1B", "3EFGIJ"), 86: ("1J", "2H"), 87: ("1K", "3DEIJL"), 88: ("2D", "2G"),
}
# each match is played by the winners of two earlier ones
LATER_ROUNDS = {
    89: (74, 77), 90: (73, 75), 91: (76, 78), 92: (79, 80), 93: (83, 84), 94: (81, 82),
    95: (86, 88), 96: (85, 87), 97: (89, 90), 98: (93, 94), 99: (91, 92), 100: (95, 96),
    101: (97, 98), 102: (99, 100), 104: (101, 102),
}


def group_table(teams, results):
    """{team: (points, goal difference, goals)}, counting only matches between these teams.

    results is a list of (team, opponent, goals, opponent's goals).
    """
    table = {team: (0, 0, 0) for team in teams}
    for team, opponent, scored, conceded in results:
        if team in table and opponent in table:
            for side, made, let_in in ((team, scored, conceded), (opponent, conceded, scored)):
                points, difference, goals = table[side]
                won = 3 if made > let_in else 1 if made == let_in else 0
                table[side] = (points + won, difference + made - let_in, goals + made)
    return table


def rank_group(teams, results, rng):
    """Best to worst. Level teams are split by their matches with each other,
    then by all their matches, then at random."""
    overall = group_table(teams, results)

    def strength(team):
        level = [t for t in teams if overall[t][0] == overall[team][0]]
        return overall[team][0], group_table(level, results)[team], overall[team], rng.random()

    return sorted(teams, key=strength, reverse=True)


def place_thirds(groups, matches=None):
    """Give each group's third-placed team a match it is allowed to play in.

    Tries one match at a time and backs up when it gets stuck. FIFA has a fixed
    table for this; where several placings are allowed, this takes the first.
    """
    if matches is None:
        matches = [match for match, (_, second) in ROUND_OF_32.items() if second[0] == "3"]
    if not matches:
        return {}
    match, *others = matches
    for group in groups:
        if group in ROUND_OF_32[match][1]:
            rest = place_thirds([g for g in groups if g != group], others)
            if rest is not None:
                return {match: group, **rest}
    return None
