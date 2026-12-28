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

## How I did it

- **Against others:** every match a team played at this World Cup except the one against Spain. On the passing chart, the dots are the eleven who started against Spain, in that match's formation. Everything is per 90 minutes, so extra time doesn't count double. Passes are per 90 minutes that both players were on the pitch.
- **Triangles:** three starters who all pass to each other at least 6 times per 90 minutes. The drop is there at 5 and 8 passes too. Saudi Arabia are the only ones who made more against Spain. Some of it is just having the ball less.
- **Where they had the ball:** FIFA doesn't publish it, but it does publish every pressure. So I turned those around: where a team was pressed is where it had the ball.
- **Could it be luck?** I picked one random match for each of Spain's opponents, 20,000 times. Their xG fell as far as it really did against Spain just once. In none of the 20,000 did they have the ball as far back as they did against Spain.
- **Is it only possession?** Partly. A team without the ball creates less against anyone. Take that away and Spain still cut their opponents' xG more than any other team did.
- **Style:** twelve traits, from pressing height to runs in behind, compared with a team's usual self.
- **Spain's players:** each player, and each pair, is compared with other teams' starters who line up in similar spots.
- **Replays:** every team gets an attack and a defence rating, adjusted for who it played. Each rating is a quarter goals, a quarter chances (xG, shots on target, close shots), a quarter territory (passes received in the final third, lines broken) and a quarter possession. I hid each real match and predicted it from the others. These four together did better than goals and xG alone. Adding pressing and off-ball runs didn't help, so they're out. The ratings also move a little in every replay, because a few matches can't pin a team down.

## What it can't tell you

- **Most teams played few matches.** Two thirds played three or four, so trust the big dark areas on the 48-team chart, not the small faint ones.
- **It's eight matches.** The drop in chances is far too big to be luck. Who changed more is a much closer call.
- **Changing isn't the same as being forced to.** I can see that a team played differently, not what its coach wanted.
- **Having the ball explains most of the change in style.** Teams go long and drop deep against anyone who keeps it. What was special about Spain is how little danger was left.
- **The ball maps only count moments under pressure.** Time on the ball with nobody near isn't in the reports.
- **Players are drawn by formation.** The reports don't say where each one really stood.
- **The replays flatter Spain.** They're judged on the tournament they won.

## How the repo works

| Folder | What's in it |
|---|---|
| `extract/` | Reads FIFA's match report PDFs and checks the tables against them |
| `data/` | The tables, ready to use |
| `analysis/` | One script per question, each drawing its chart or printing its numbers |
| `figures/` | The charts |
| `tests/` | Checks on the data and on the numbers behind the charts |

The data is already here, so there's nothing to download. Run any script from the main folder:

```bash
pip install -r requirements.txt
```

```bash
python analysis/passing_change.py
```

| Script | Question |
|---|---|
| `analysis/passing_change.py` | How did each team's passing change against Spain? |
| `analysis/ball_by_team.py` | Where did each of the 48 teams have the ball? |
| `analysis/pushed_back.py` | Where did they have the ball, and where did they press? |
| `analysis/spain.py` | What did Spain do? |
| `analysis/who_bends_whom.py` | Who had to change? |
| `analysis/how_spain_won.py` | Is it real, or luck? |
| `analysis/replays.py` | Would Spain win it again? |

`python -m pytest` runs the tests.

The data comes out of FIFA's 104 match report PDFs. The shot, pressing and passing positions are read off the pitch drawings by `extract/extract_locations.py`, and `extract/check_against_reports.py` compares the tables with the reports. The flags come from the reports too (`extract/extract_flags.py`).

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
| `flags/` | team | 48 |

Match-level columns are defined in [`data/COLUMNS.md`](data/COLUMNS.md). Source: FIFA post-match reports.
