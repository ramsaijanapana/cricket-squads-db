# Squad pack, version 1 (JSON)

A squad pack replaces the names, teams and players of the game's invented world when a career or stand-alone match is created. Without a pack the world is unchanged. The reader is `src/management/roster.ts` (`readRoster`), and `createWorld(seed, manager, clubId, franchiseId, edits, roster)` takes the result as its sixth argument. Edit packs (`second-new-ball-edits`) are a separate file type, tied to one world, and still work on top.

## Places a pack can fill

A pack fills as many as it wants and the game generates the rest. The place decides pitches and climate.

| Places | Ids |
|---|---|
| 8 nations | `mar san cor vel aus kar ila het` |
| 8 national sides | `n-<nation>` |
| 48 clubs | `c-<nation>-0` to `c-<nation>-5`, strongest first |
| 8 franchises, or 10 | `f1` to `f8`, plus `f9` and `f10` together |

The packs here put England in `mar`, India in `san`, West Indies in `cor`, South Africa in `vel`, Australia in `aus`, Pakistan in `kar`, Sri Lanka in `ila` and New Zealand in `het`. Players of any other country use the nation `oth`, with the country's name in `country`.

```json
{
  "app": "second-new-ball-squads",
  "v": 1,
  "label": "World cricket, December 2026",
  "asOf": "2026-12-26",
  "sources": [{ "name": "…", "url": "https://…", "licence": "…", "retrieved": "2026-12-26" }],
  "nations": { "mar": { "name": "…", "short": "ABC" } },
  "teams": {
    "c-mar-0": { "name": "…", "short": "ABC", "ground": "…", "city": "…", "play": { "soil": "brown", "seam": 80, "pace": 55, "bounce": 55, "turn": 25, "cloud": 72, "humidity": 65, "dew": 20, "rain": 55, "outfield": 65, "temp": 18, "straight": 70, "square": 65 }, "colors": ["#112233", "#ffffff", "#ddaa00"], "squad": ["key-1"] },
    "n-mar": { "squad": ["key-1"] }
  },
  "comps": { "fc-mar": { "name": "…", "short": "…" } },
  "players": {
    "key-1": {
      "first": "…", "last": "…", "nation": "mar", "born": "1998-04-17", "hand": "R",
      "role": "fast bowler", "bowl": "RP",
      "ratings": { "bat": { "vsPace": 30 }, "bwl": { "pace": 80 }, "fld": {}, "men": {} },
      "quit": ["TEST"],
      "career": { "int|ODI": [10, 4, 2, 31, 40, 12, 1, 0, 0, 3, 0, 540, 470, 18, 4, 4, 32, 0, 3, 0] }
    }
  }
}
```

## Rules

One unknown field, id or bad value refuses the whole file, with a message that says where it is.

**Teams**
- Name up to 32 characters, `short` 2 to 4 capitals or digits. `ground` (up to 40) and `city` (up to 30) come together. National sides have no ground.
- `colors` are three hex values: shirt, trim, accent. Shirt and trim need a contrast above 1.15.
- Club squads have 1 to 26 men, franchises 11 to 25, national squads 11 to 20. Clubs below 19 are filled up with invented squad players for the roles they lack.
- A player is in at most one club and one franchise. They may also be in their own nation's squad.

- `play` says how the ground plays, and needs a `ground`. All fields are given, or `play` is left out. `soil` is brown, red, black, grey or straw. `seam`, `pace`, `bounce`, `turn`, `cloud`, `humidity`, `dew`, `rain` and `outfield` are whole numbers from 0 to 100, with 50 as the world average. `temp` is the usual afternoon temperature in Celsius (0 to 50). `straight` and `square` are boundary lengths in metres (55 to 90). Game versions from before this field refuse a pack that has it.

**Players**
- Key: lower-case letters, digits and hyphens, up to 40 characters.
- `last` (2 to 24 characters) and `nation` are required. `first` is required but may be empty, for men with one name.
- `born`, `hand`, `role`, `bowl`, `ratings`, `quit`, `club` and `career` may be left out. The game makes up a missing age, hand, role or rating to suit the squad.
- `role` is one of: opener, top order, middle order, finisher, keeper, batting all-rounder, bowling all-rounder, fast bowler, swing bowler, seam bowler, off-spinner, leg-spinner, left-arm spinner, wrist-spinner.
- With a role, `bowl` is required: `RP LP OB LB SLA LW` or null. Bowlers need the style that fits their role. Without a role, `bowl` and `ratings` are not allowed.
- Ratings are whole numbers from 3 to 98. Any left out are generated around those given.
- `quit` lists formats the player no longer plays: `T20`, `ODI`, `TEST`.
- `club` names a real club that has no place in the game. The player then belongs to nobody in the game's leagues, is off the transfer market while that contract runs, and still plays for franchise and country.

**Career lines** (keys `int|TEST`, `int|ODI`, `int|T20`, `fr|T20`, `dom|TEST`, `dom|ODI`, `dom|T20`) hold 20 whole numbers: matches, innings, not outs, runs, balls faced, highest score, highest score not out (0 or 1), hundreds, fifties, fours, sixes, balls bowled, runs conceded, wickets, maidens, best wickets, best runs, five-wicket innings, catches, stumpings.

**Competitions**: `fc-`, `od-` or `t20-` followed by a nation, plus `fr`, `wc-T20` and `wc-ODI`. Name up to 40 characters, short name up to 20.

**File**: up to 4,000 players and 4 MB. No photos, faces, logos or kit designs.

## What the game does with it

- The same seed and the same pack always give the same world, and a saved game holds everything, so the pack is not needed again.
- When a pack brings franchise squads, those squads stand for the first season. The first auction is a year later.
- With ten franchises each side plays 14 league games.
