# How the ratings are worked out

The ratings are estimates made for a game. They come from ball-by-ball records and a fixed method, not from anyone's opinion of a player, but the method contains judgements, listed below. The code is `tools/ratings.py` and `tools/build.py`.

## Method

1. **Every ball counts once.** `tools/scan.py` adds up runs and wickets for each batter against each bowler, by competition and year. A ball from 2.5 years ago counts half as much as one from today.
2. **Quality of opposition.** For each format a weighted ridge regression explains runs a ball, and separately wickets a ball, by the batter, the bowler, and the competition and year. A batter is judged against the bowlers he actually faced. Run outs do not count for the bowler.
3. **One value.** A wicket is worth 6 runs in T20, 20 in one-day cricket and 30 in first-class cricket.
4. **Scale.** In each format the median established player is put at 61, with 7.5 points for each standard deviation, plus the standard of the competitions he played in.
5. **Small samples.** A player with few balls is pulled towards an ordinary rating for his role. A player seen in only one format carries half of what he has above 56 into the others.
6. **Spread.** Values above 58 are stretched by 1.35, because step 5 bunches the best together. Values between 35 and 76 are lifted by up to 7, so that club sides match the level that the game's wages and scoring were tuned for. Good bowlers get up to 7 more points (`BOWL_LIFT`), because without them real sides scored about 25% too many runs in the game's Tests. The order of the bowlers does not change.
7. **Skills.** The overall value is split using what the records show: results against pace and spin, six hitting, singles, economy, wickets, and how a player's T20 results differ from his first-class ones.

## What is judgement

- **Standard of competitions** (`STANDARD` in `tools/ratings.py`), from 8 for Tests to -7 for the Nepal Premier League. Too few players move between some leagues to measure it.
- **Pace** comes from the listed bowling type ("fast", "fast-medium"), not from speed guns.
- **Keeping** depends mostly on how much someone has kept, because the records do not hold missed chances.
- **Role** comes from batting position, overs bowled and listed style. When a style had to be guessed, the player has a `guessed` field.

## Known gaps

- Cricsheet has no Ranji Trophy, Vijay Hazare, Quaid-e-Azam Trophy, West Indian first-class or Sri Lankan domestic matches. Players known only there have `ratings: null`, and the game gives them ordinary squad-player ratings.
- Career lines cover the matches Cricsheet has. For older players they can fall short of the official totals.
- `evidence` runs from 0 to 1 and says how far the records decided a rating.
