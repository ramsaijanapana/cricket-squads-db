# How the grounds are worked out

`data/grounds.json` describes the home ground of every club and franchise. Numbers run from 0 to 100, and 50 is the average of the eight nations. The code is `tools/grounds.py`; the inputs are in `sources/grounds.json`.

| Field | Where it comes from |
|---|---|
| `seam`, `turn` | A first judgement of the ground, moved towards what Cricsheet's matches there show: how much of the bowling captains gave to spin, and how often pace and spin took wickets, against the same format worldwide. Matches decide at most 40% of `seam` and 55% of `turn`, because a home side's own bowlers also shape those numbers. |
| `outfield` | Fours per ball against the same format worldwide, at most 60%. Slow scoring and big boundaries lower it too. |
| `cloud`, `humidity`, `rain`, `temp` | The city's climate table on Wikipedia, for the months of the home season. IPL grounds use March to May. |
| `dew` | An estimate from humidity, clear skies and how much the night cools. |
| `soil`, `pace`, `bounce`, `straight`, `square` | Judgement. Boundary lengths are typical, as ropes move from match to match. |

`balls` is how many balls the measurement had. `filled` lists weather that the city's article did not give. The average of the other grounds in that country is used instead.

Nine grounds have no match in Cricsheet, so `seam` and `turn` there are judgement alone. To change a judgement, edit `sources/grounds.json` and run `tools/grounds.py`, `tools/pack.py` and `tools/check.py`.
