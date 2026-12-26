# Cricket squads database

Real cricket teams, squads and players as plain JSON, with ratings worked out from ball-by-ball records, and ready-made squad packs for the game Second New Ball.

**As of 26 December 2026:** 1,824 players, 105 teams: 8 national sides, 87 domestic clubs and the 10 Indian Premier League sides.

This is an unofficial fan project. It is not connected with, or approved by, any board, league, team or player. It holds names and facts only: no photos, logos or kit designs. Team colours are plain approximations.

## Use it in the game

Download [`packs/world.json`](packs/world.json) and import it as a squad pack when you start a career. It needs a version of the game from 26 December 2026 or later; older ones refuse the file. The game has six clubs for each nation, so the pack uses the six with the strongest squads. To pick others, change `"strongest"` in `sources/pack.json` to a list of six team ids and run `python3 tools/pack.py`.

## What is in it

| File | Holds |
|---|---|
| `data/players.json` | Name, country, birth date, batting hand, bowling style, role, career totals, ratings and ids at Cricsheet, ESPNcricinfo and Wikidata |
| `data/squads.json` | The players of each team, with the source and date of each squad |
| `data/teams.json` | Name, short code, ground, city, colours |
| `data/grounds.json` | How each home ground plays: help for seam and spin, weather, soil, boundaries |
| `packs/` | The game's import files |
| `sources/` | Squads typed in from published lists, corrections (`fixes.json`) and pack choices (`pack.json`) |
| `docs/` | [Pack format](docs/SQUAD_PACK.md), [how ratings are made](docs/RATINGS.md), [how grounds are worked out](docs/GROUNDS.md), [sources and dates](docs/SOURCES.md) |

Something unknown is `null`, not guessed. Of the 1,824 players, 447 have no birth date, 492 have no batting hand and 215 have no ball-by-ball record.

## Refresh it

Needs Python 3.11 or later with `numpy` and `scipy`, and about 130 MB of downloads.

```sh
python3 tools/fetch.py raw          # Cricsheet matches and people
python3 tools/scan.py raw raw       # add up every ball
python3 tools/facts.py raw raw      # birth dates and styles
python3 tools/build.py raw raw      # players, squads, ratings
python3 tools/grounds.py raw raw    # pitches and weather
python3 tools/pack.py               # packs/world.json
python3 tools/check.py              # must say "No problems found."
```

England, Australia, New Zealand, India and every national side refresh by themselves, from recent line-ups. When a new season starts, move the dates in `LINEUPS` in `tools/build.py`. The squads of Pakistan, South Africa, the West Indies, Sri Lanka and the IPL come from published lists in `sources/`, so they need a new list. Set the new date in `sources/pack.json`.

To correct a player, add them to `sources/fixes.json` instead of editing `data/`, which is rebuilt each time.

## Licence

The tools are under the MIT licence. The data is under the Open Data Commons Attribution Licence, because much of it is derived from [Cricsheet](https://cricsheet.org/). Details are in [LICENSE.md](LICENSE.md).

If you are a player and want something corrected or removed, open an issue.
