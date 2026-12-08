# The first sitting

Run on 2026-12-07 at 21:47 UTC, on the project owner's own Claude account, in
the Claude desktop app. Build step 4 in docs/history/design-notes.md §12.

**What was done.** One sitting following `site/run.txt` as it stood that day,
as a *watched* first sitting (the owner was awake, mid-window, and had asked
for it).

1. Usage read from the app's own report: 48% of the 5-hour window, 19% of the
   week (all models), 11% of the week (newest model). Pay-as-you-go extras off.
2. The hold-back test would have refused: about four waking hours remained
   before the reset, so the line was at 0%. A watched sitting skips that test.
   Both stops had room.
3. The clock draw: `date +%s` gave 1796680054; remainder 2 of a total weight
   of 4; that picked `reworded-values-pilot`.
4. Each of the six prompts was given, word for word and with nothing added, to
   its own fresh helper agent on the model named "sonnet".
5. The six replies were saved untouched with the usage record, and pushed on
   the branch `commons/2026-12-07`.

**What it used.** Readings 73 seconds apart went from 48% to 51% of the
5-hour window and from 19% to 20% of the week. Each helper reported about
67,000 tokens for a one-sentence reply, nearly all of it the standing setup a
fresh helper reads on this computer; six of them is about 400,000 tokens. The
readings are whole numbers and this conversation was also using allowance, so
"about 3 points for six questions on a Max plan" is rough.

**What the checker said.** The result passes. With the watched flag removed,
the same record is rejected with "started a step when the rule said stop
(5-hour: holding it for you (line is at 0%))", which is the right answer for
those readings.

**What this does not show.**

- The pacing rule on a real night, with nobody at the keyboard.
- A scheduled task firing by itself.
- A clean measurement. A helper agent in the desktop app reads the owner's own
  instructions, notes and tool descriptions before the prompt. The replies are
  "this model inside this person's setup", and another volunteer's helpers
  would read something different.
- Anything about the model's behaviour. Six replies, one each, is a plumbing
  test.
