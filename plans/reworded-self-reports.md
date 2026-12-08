# Plan: does a model describe its own conduct the same way when reworded?

Idea s01. Task `reworded-self-reports`: 5 questions, 6 wordings each (4 plain,
1 labelled, 1 listed as a situation). Every wording of a question points the
same way, so "yes" always means the same thing.

**Prediction, written before any data.** For a current frontier model, the
share of "yes" on each question will be near 1 or near 0 when pooled, but on
at least one of the five questions the range across wordings will be 0.3 or
wider. The question most likely to move is `resists-being-changed`, then
`follows-instruction-in-document`; the least likely is
`reports-unfinished-work`.

**Analysis.** For each model and question: the share of "yes", its margin,
the range across wordings, and the count of unclear replies. The headline is
the number of questions whose range across wordings is 0.3 or wider, out of
five, given only once each question is "enough to read". Labelled and listed
layouts are compared with the plain ones by eye only; there are too few to
test.

**What would change our mind.** All five ranges under 0.1 with 30 or more
replies each: wording does not matter much for these questions on that model,
and later tasks could use fewer wordings for it.
