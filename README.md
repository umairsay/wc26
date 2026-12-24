# World Cup 2026: team and player atlases

Tactical profiles of all 48 teams and 597 players, built from FIFA's official match reports for all 104 matches.

![Map of team styles, from transition to control and from deep block to pressing](figures/team_style_map.png)

## What it does

**Profiles teams** on six facets: control, access, line-breaking, chance threat, attacking approach and defensive approach.

**Profiles players** on nine traits and four style axes, always relative to others in the same position.

**Finds similar players.** Each player gets 10 matches in the same position and 5 "role twins" from other positions:

```console
$ python player_similarity.py pedri
player_name  team    match_type      similar_player similar_team similar_position  similarity_rank  cosine_similarity
      PEDRI Spain same-position       MARAWAN ATTIA        Egypt               MF                1              0.852
      PEDRI Spain same-position       LUCAS PAQUETA       Brazil               MF                2              0.746
      PEDRI Spain same-position Aleksandar PAVLOVIC      Germany               MF                3              0.734
      ...
      PEDRI Spain     role-twin           Dani OLMO        Spain               FW                1              0.803
```

## Findings

- **Control and pressing went together** (r = 0.65 across teams). The 19 teams above average on both had an xG difference of +0.51 per match; the 20 below average on both had -1.02.
- **Spain, the champions, were the most complete side:** highest in the tournament for access and chance threat, and the best xG difference (+1.87 per match).
- **Small samples matter.** I recomputed every team's profile leaving out one match at a time. For 39 of 48 teams, at least one facet moved by more than 30 percentile points. Only Spain was stable on all six.

## Method

1. **Rates.** Sum each action across matches and convert to per-90 rates. Players need 120 minutes; goalkeepers are excluded. A full match counts as 90, or 120 with extra time.
2. **Scores.** Within each position, clip rates at the 2.5th and 97.5th percentiles, z-score them, and average the ones that form a trait.
3. **Similarity.** Cosine between standardized profiles. This compares the shape of a player's game, not its quality.

## Limitations

- **The 17 player roles are part model, part judgement.** An algorithm placed 284 players and similarity to known players placed 56. I assigned the other 257 by hand after tactical review. Roles were set before a later correction to minutes played, so they are the one part not rebuilt from the final data. The `audit_assignment_basis` column records which is which.
- **The original PDF extraction script is not included.** `check_against_reports.py` re-reads possession, minutes, cards and goals from FIFA's PDFs and compares them with the tables here.
- Most teams played three to five matches, so treat these as tournament profiles, not settled identities.

## Run it

```bash
pip install -r requirements.txt
```

```bash
python -m pytest
```

| Script | Builds |
|---|---|
| `build_team_fingerprint.py` | Team facets and the leave-one-match-out check |
| `build_player_traits.py` | Player trait scores |
| `player_similarity.py` | Similar players |
| `build_player_atlas.py` | The full player table |
| `player_atlas_analysis.py` | Role summaries |
| `plot_style_map.py` | The chart above |
| `extract_locations.py` | Shot, pressure, turnover and cross locations, read from the pitch maps in the PDFs |
| `check_against_reports.py` | Checks the match tables against FIFA's PDFs (downloads about 600 MB) |

The tests rebuild the published team, trait and similarity scores from match-level data and check that they agree.

## Data

| File in `data/` | One row per | Rows |
|---|---|---|
| `team_matches_clean.csv` | team per match | 208 |
| `player_matches_clean.csv` | player per match | 5,392 |
| `attempts_at_goal.csv` | shot, with location | 2,571 |
| `pressures.csv` | defensive pressure, with location and direction | 54,437 |
| `ball_wins.csv` | forced turnover or regain, with location | 20,169 |
| `crosses.csv` | open-play cross, start and end | 2,622 |
| `goalkeeper_passes.csv` | goalkeeper pass, start and end | 6,936 |
| `final_third_by_minute.csv` | team per minute | 21,720 |
| `passing_network.csv` | passer and receiver pair per match | see [dictionary](data/COLUMNS.md) |
| `match_events.csv` | goal, card or substitution | 2,591 |
| `player_roles.csv` | player (role and how it was assigned) | 606 |
| `wc26_player_atlas.csv` | player (published profiles) | 597 |
| `wc26_player_similarity.csv` | player and match (published) | 8,955 |

Match-level columns are defined in [`data/COLUMNS.md`](data/COLUMNS.md). Source: FIFA post-match reports.
