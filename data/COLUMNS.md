# What the columns mean

Most columns are named after the label in FIFA's reports, so this only covers what the name doesn't tell you. `*` stands for several columns that start the same way.

Things to know first:

- **Own goals** count in a team's score, but not in any player's goals or in the shot table. There are 14.
- **Phase percentages** don't add up to 100. FIFA lets the phases with the ball overlap, and leaves gaps between the ones without it.
- **Extra time** is included in the totals, so divide by minutes before comparing matches.
- **A blank** in the player table usually means he didn't play.

## team_matches_clean.csv

One row per team per match.

| Columns | Meaning |
|---|---|
| `match_id`, `round`, `date`, `venue`, `kick_off`, `team`, `opponent` | From the cover page. Kick-off is local time |
| `is_home` | Listed first in the report, not really at home |
| `team_score`, `opponent_score`, `goals` | The final score, own goals included. `goals` is the same number from a different page |
| `formation` | As drawn on the team sheet |
| `possession_pct`, `contested_possession_pct` | FIFA has a third share for when nobody has the ball, so the two teams don't add up to 100 |
| `xg`, `shots`, `shots_on_target`, `passes`, `passes_completed`, `pass_completion_pct`, `ball_progressions`, `second_balls`, `receptions_final_third` | Match totals |
| `crosses` | All crosses tried, set pieces included |
| `completed_line_breaks`, `defensive_line_breaks` | All lines broken, and just the last one |
| `def_pressures`, `def_pressures_direct`, `forced_turnovers`, `avg_pressure_duration_s`, `ball_recovery_time_s`, `pushing_on`, `pushing_on_into_pressing`, `pressing_direction_*` | Pressing. Recovery time is how long it takes to win the ball back |
| `total_distance_km`, `zone4_low_speed_sprint_km` | Zone 4 is 20 to 25 km/h |
| `phase_*_pct` | Share of the time in each phase of play |
| `ip_*`, `oop_*` | Team shape in metres, with the ball (`ip`) and without it (`oop`): width, length, and how far the back line is from its own goal |
| `lb_4u_*`, `lb_3u_*`, `lb_2u_*` | Line breaks tried against a defence set up in four, three or two lines, and whether they ended inside or outside its shape |
| `offers_made_*`, `offers_received_total` | Showing for the ball, by third of the pitch and by inside or outside the other team's shape |
| `movement_*` | The offers that came from a run, by type. Only the totals by phase are printed in the report |
| `possession_regained_total`, `interceptions_total`, `tackles_total`, `blocks_total`, `possession_contests_total` | Winning the ball back |
| `possession_actions_per_defensive_action` | How many actions the other team gets before a challenge. Lower means more pressing |
| `total_set_plays`, `corner_*`, `freekick_*`, `total_free_kicks`, `total_penalties`, `total_corners`, `total_throw_ins` | Set pieces. Small numbers, so careful with averages |

## player_matches_clean.csv

One row per player in the squad per match, unused subs included.

| Columns | Meaning |
|---|---|
| `match_id`, `team`, `player_number`, `player_name`, `position`, `started` | From the team sheet |
| `minutes_played` | Worked out from subs and red cards. A full match is 90, or 120 with extra time. The reports don't give stoppage time, so someone who came on in it gets 1 |
| `yellow_card_minute`, `red_card_minute`, `own_goal_minute` | Blank if it didn't happen. A second yellow counts as the red |
| `goals`, `ip_goals` | The same number from two different pages |
| `fx`, `fy` | Where a starter is on the formation diagram. `fx` goes from his own goal (0) to the other one (1), `fy` from left to right |
| `formation_x`, `formation_y` | The same before turning the away teams round. Use `fx` and `fy` |
| `lb_attempted`, `lb_completed`, `lb_completion_pct` | Line breaks |
| `lb_through`, `lb_around`, `lb_over`, `lb_pass`, `lb_cross`, `lb_ball_progression` | How he tried to break the line |
| `lb_attacking_*`, `lb_midfield_line`, `lb_defensive_line`, `lb_3u_*`, `lb_2u_*` | Which line |
| `passes_attempted`, `passes_completed`, `pass_completion_pct`, `switches_of_play`, `ball_progressions`, `take_ons`, `step_ins`, `attempts_at_goal` | On the ball |
| `crosses_attempted`, `crosses_completed` | All crosses |
| `cross_*` | Open play only, by type |
| `total_offers`, `offers_received`, `offer_*` | How often he showed for the ball, how often he got it, and the type of run |
| `pressing_direct`, `pressing_indirect`, `pushing_on`, `pushing_on_into_pressing` | Closing opponents down. |
| `tackles_made`, `tackles_won`, `blocks`, `interceptions`, `clearances`, `duels_won_*`, `possession_contests_won`, `loose_ball_receptions`, `possession_regains`, `possession_interrupted` | Defending |
| `total_distance_m`, `zone*_distance_m`, `high_speed_runs_zone3`, `sprints_zone4_5`, `top_speed_kmh` | Running. The zones are 0 to 7, 7 to 15, 15 to 20, 20 to 25 and over 25 km/h |
| `gk_*`, `gp_*`, `ac_*` | Starting goalkeepers only: passing, shots faced and crosses dealt with. The punches, claims and tips don't always add up in the report |

## passing_network.csv

One row for every passer and receiver in a team, zeros included.

`passes` is completed passes. It comes out about 18 a match below the team total, close to the number of throw-ins, so FIFA seems to leave those out.

## attempts_at_goal.csv

One row per shot.

- `minute` counts from zero, so it's one less than on the scoreboard.
- `outcome`, `body_part`, `delivery_type`: in FIFA's words.
- `x`, `y`: where the shot was taken. `goal_y`, `goal_z`: where it crossed the goal line, in metres from the middle of the goal and off the ground. Blank for the 611 that FIFA doesn't show, mostly blocks.
- `shot_number`: order in FIFA's list.

Five goals are missing from FIFA's list: Kamada (matches 11 and 36), Cunha (29), Yilmaz (59) and Diarra (62). A Haaland goal in match 18 is down as "Goal Prevented". Use `match_events.csv` to count goals.

## Positions on the pitch

These are read off the pitch drawings. `x` is metres from the team's own goal (0 to 105) and `y` is metres from its left touchline (0 to 68). Apart from shots, the drawings don't say which player it was.

- **pressures.csv**: `direction` is where the arrow points, in degrees. 0 is towards the other goal and 90 is towards the right touchline. `type` is how the opponent was shown: outside, inside, neutral or from behind.
- **ball_wins.csv**: forced turnovers and regains. The drawings show about 11 more regains a match than the printed total, probably because they include duels.
- **crosses.csv**: open play, from `x`, `y` to `end_x`, `end_y`.
- **goalkeeper_passes.csv**: the same, with `type` for feet, hands or throw.
- **final_third_by_minute.csv**: `distributions` is passes into the final third. Minute 48 in `period` 1 is 45+3, and period 2 starts again at 46.

## match_events.csv

One row per goal, card or sub. `minute` and `added_time` are as printed, so 90+3 is 90 and 3. A few cards are printed as 93 instead.
