# Can an agent apply the pacing rule from written instructions?

Run on 2026-12-07. Reported in docs/history/design-notes.md §4.

- `prompt.txt`: exactly what the model was given. The rule is copied from
  `site/run.txt` as it stood that day, followed by 12 made-up readings.
- `expected.json`: what `client/pace.py` says for the same 12 readings.
- `run.sh <model> <thinking setting> <output file>`: one isolated Codex request
  (read-only sandbox, the person's config and rules ignored, nothing saved).
- `luna_none.txt`, `luna_low.txt`, `luna_medium.txt`, `terra_low.txt`: the raw
  replies. `luna` is gpt-5.6-luna, `terra` is gpt-5.6-terra.
- `score.py <reply files>`: compares replies with `expected.json`.

Result: 8/12, 12/12, 12/12, 12/12 decisions matching. One run each.
