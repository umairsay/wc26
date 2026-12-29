# Atlas

How every team and player at the 2026 World Cup played. This is where the whole project started: teams and players are more than one number.

![Map of all 48 teams, from counter-attacks to keeping the ball and from sitting deep to pressing high](teams.png)

## Teams

Six scores for each team: control, access, penetration, threat, attack and defence.

- Spain are first of 48 for control, access and threat.
- Teams who keep the ball tend to press high too (correlation 0.69).
- A few matches don't tell you much. For 39 of the 48 teams, leaving out one match moves at least one score by more than 30 places out of 100. Spain are the steadiest.

```bash
python atlas/teams.py
```

## Players

![The 17 roles, what each one does more or less of, and the players who fit it closest](roles.png)

597 outfield players, each with a role, twelve style ratings against others in his position, and the players most like him.

An algorithm placed 284 players in a role, 56 went with the players they were most like, and I placed the other 257 myself.

```console
$ python atlas/players.py pedri

PEDRI (Spain), 500 minutes
Regista or False Nine

Out of 100, against his position
  line breaking           98  ####################
  passing                 97  ###################
  showing for the ball    96  ###################
  ...

Plays like
  MARAWAN ATTIA (Egypt), 0.85
  LUCAS PAQUETA (Brazil), 0.75
  ...
```

"Plays like" is about style, not how good they are.
