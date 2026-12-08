# How this study's tables are made

| File | Made by | From |
|---|---|---|
| `data/pairs.csv` | `make_pairs.py` | `tasks/reworded-values-pilot/task.json` and `results/reworded-values-pilot/SkyeNygaard-2026-12-07/replies.jsonl` |

`run.sh OUT` runs everything and writes pairs.csv into the folder OUT. Run it
from the top of the project:

    bash studies/pilot-reworded-values/code/run.sh /tmp/out

Python 3.9 or later, standard library only. It takes under a second.
