# Joining for real

7 December 2026. The project's owner went through `site/join.txt` as a
volunteer would, in the Claude desktop app, to create the first real
scheduled task. Build step 6 in docs/history/design-notes.md §12.

**Answers given:** asleep 11:30pm to 8am Eastern; the computer stays awake
overnight with the app open; sometimes runs into the 5-hour limit; weekly use
"most, or not sure"; twice a night; model Opus. Pay-as-you-go extras were off.

**What was created:** one scheduled task, every night at midnight and 5am
Eastern, holding `site/run.txt` with those settings filled in.

**What went wrong on the way.**

1. The page asks for connectors and other folders to be removed from the
   task. The app's scheduling tool has no way to do that. The owner was told
   before agreeing.
2. Naming the model while creating the task made the app save it with no
   permission mode, so its runs would have waited at the first action that
   needed a yes. With nobody there at midnight, nothing would have happened.
   The task was deleted before it ever ran and created again without a model,
   which keeps the session's Auto mode; the model was set afterwards.
3. The page says to do a first sitting with the owner watching. One had been
   done earlier the same day, and a second would have used up a practice task
   the night sittings need, so it was skipped.

**Still unknown until the first night:** whether a fresh session finds the
usage tool, applies the rule correctly, and can pull and push from the
project folder without help.
