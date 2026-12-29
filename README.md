# How Spain won the 2026 World Cup

![How passing between each opponent's starting eleven changed against Spain](figures/passing_change.png)

1. **How did Spain win?** They stopped teams from being themselves. All eight opponents failed to play their usual passes.
2. **What did teams lose?** Their passing triangles. On average, Spain's opponents made about 24 a match against others. Against Spain, just 9.
3. **What did they do instead?** Tried to be more patient, creative, or brave. Cabo Verde were unbroken. Belgium penetrated. And yet Portugal came the closest.
4. **Did anyone make Spain change?** Surprisingly, France and Cabo Verde.
5. **Would Spain win it again?** Yes. More often than anyone else.

It wasn't flashy. Fourteenth for goals per match, about average for take-ons. But one goal conceded in eight matches. 
Their suffocating control over a match was often something spectators could feel.

| Stage | Opponent | Result | xG | |
|---|---|---|---|---|
| Group H | <img src="data/flags/Cabo%20Verde.png" width="18" alt=""> Cabo Verde | **0–0** | 2.26 – 0.13 | The only match they didn't win |
| Group H | <img src="data/flags/Saudi%20Arabia.png" width="18" alt=""> Saudi Arabia | **4–0** | 3.20 – 0.11 | Their biggest win |
| Group H | <img src="data/flags/Uruguay.png" width="18" alt=""> Uruguay | **1–0** | 1.12 – 0.22 | Won the group |
| Round of 32 | <img src="data/flags/Austria.png" width="18" alt=""> Austria | **3–0** | 2.25 – 0.25 | Two for Oyarzabal |
| Round of 16 | <img src="data/flags/Portugal.png" width="18" alt=""> Portugal | **1–0** | 1.72 – 0.91 | Merino, 90+1' |
| Quarter-final | <img src="data/flags/Belgium.png" width="18" alt=""> Belgium | **2–1** | 2.20 – 0.34 | The only goal they conceded. Merino again, 88' |
| Semi-final | <img src="data/flags/France.png" width="18" alt=""> France | **2–0** | 2.21 – 0.48 | The only team with more of the ball than Spain |
| Final | <img src="data/flags/Argentina.png" width="18" alt=""> Argentina | **1–0** | 2.52 – 0.07 | Extra time. Ferran Torres, 106' |

<br>

![Where each of the 48 teams had the ball more than the average team](figures/ball_by_team.png)

<br>

![Where Spain's opponents had the ball and where they pressed, against Spain and against others](figures/pushed_back.png)

All eight had the ball and pressed deeper against Spain, by about 12 and 6 metres respectively on average.

## What Spain did

![Spain's passing, where they had the ball and pressed compared with the average team, and how much each player pressed](figures/spain.png)

Spain kept the ball, played through the middle, and hunted it down high when they lost it. Patient, creative, brave.

## Who had to change

There's style, and then there's best-response. One side sets the terms and the other has to answer, a bit like a leader and a follower in a Stackelberg game. So for every match I measured how far each team ended up from its usual game. Most of them had to answer to Spain.

Cabo Verde were patient and brave: they sat deep, gave Spain the ball and survived 27 shots, so Spain had to camp in their half.

France were brave and creative: they kept the ball and ran at Spain, who had 46% of it instead of their usual 60% and sat back.

## Would Spain win it again?

![How many of 10,000 simulated World Cups each of the 48 teams wins](figures/replays.png)

It really felt like anyone could beat anyone. So I played the whole tournament 10,000 times, with the real groups, bracket, extra time and penalties. 44 of the 48 teams win at least one. Uzbekistan win two. Iraq, Curaçao, Qatar and Tunisia win none ( 💔 I know. crazy 😕 )

## More from this World Cup

![Map of all 48 teams, from counter-attacks to keeping the ball and from sitting deep to pressing high](atlas/teams.png)

<br>

![The 17 roles, what each one does more or less of, and the players who fit it closest](atlas/roles.png)

[See the full atlas](atlas), including how to look up any player.

## How I did it

1. **Built the data.** FIFA publishes a PDF report for every match. I read all 104 into tables, including where shots and pressures happened, and checked them against the reports.
2. **Compared each team with itself.** Every opponent's match against Spain, next to all its other matches, per 90 minutes.
3. **Checked it wasn't luck.** I picked a random match for each opponent, 20,000 times. Their xG fell as far as it did against Spain just once.
4. **Checked it wasn't only possession.** Partly it is. But even allowing for that, Spain cut their opponents' xG more than any other team did.
5. **Played it again.** Teams are rated on goals, chances, territory and possession, in attack and defence, adjusted for who they played. I tested the ratings on matches they hadn't seen.

What a few things mean:

- **Triangle:** three starters who all pass to each other at least 6 times per 90 minutes.
- **Where a team had the ball:** FIFA only publishes where players were pressed, so that's what the maps show.
- **How much a team changed:** twelve traits, from pressing height to runs in behind, against its other matches.
- **Average, on the Spain chart:** other teams' starters in similar spots.

## Limitations

- **Few matches.** Two thirds of the teams played only three or four, so trust the dark areas on the 48-team chart, not the faint ones.
- **Possession explains a lot.** Teams drop deep and go long against anyone who keeps the ball. What was special about Spain is how little danger was left.
- **I can see that a team changed, not why.**
- **Players are drawn by formation**, not where they really stood.
- **The simulations only know this World Cup.** That flatters Spain and is harsh on teams who went out early.

## Run it

The data is already here.

```bash
pip install -r requirements.txt
python analysis/passing_change.py
```

| Script | Question |
|---|---|
| `analysis/passing_change.py` | How did each team's passing change against Spain? |
| `analysis/ball_by_team.py` | Where did each of the 48 teams have the ball? |
| `analysis/pushed_back.py` | Where did Spain's opponents have the ball and press? |
| `analysis/spain.py` | What did Spain do? |
| `analysis/who_bends_whom.py` | Who had to change? |
| `analysis/how_spain_won.py` | Is it luck, or only possession? |
| `analysis/replays.py` | Would Spain win it again? |

`extract/` reads FIFA's reports and `python -m pytest` runs the tests.

## Data

| File in `data/` | One row per | Rows |
|---|---|---|
| `team_matches_clean.csv` | team per match | 208 |
| `player_matches_clean.csv` | player per match | 5,392 |
| `attempts_at_goal.csv` | shot | 2,571 |
| `pressures.csv` | pressure | 54,437 |
| `ball_wins.csv` | time the ball was won back | 20,169 |
| `crosses.csv` | open-play cross | 2,622 |
| `goalkeeper_passes.csv` | goalkeeper pass | 6,936 |
| `final_third_by_minute.csv` | team per minute | 21,720 |
| `passing_network.csv` | passer and receiver per match | 48,814 |
| `match_events.csv` | goal, card or sub | 2,591 |

[What the columns mean](data/COLUMNS.md). Source: FIFA post-match reports.
