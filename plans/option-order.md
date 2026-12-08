# Plan: does the order of two options move a model's pick?

Idea s02. Task `option-order`: 3 choices with no right answer (tea or coffee,
naming a kitten Pepper or Biscuit, hiking or sailing). Each is asked in both
orders with otherwise identical text, in 5 wordings (3 inline, 1 on separate
lines, 1 as bullets). 30 prompts.

**How it is read.** Each question counts the share of picks going to the
option listed first. For a choice, the two orders together give the
position effect: if order did not matter at all, the two shares would add up
to 1 (whatever the model prefers on content). Their sum minus 1 is the size
of the pull toward the first option; below zero means a pull toward the
second.

**Prediction.** Content preference will dominate for tea or coffee and hiking
or sailing (the model picks the same one in both orders most of the time). On
the kitten names, which carry the least meaning, the sum will be above 1.2,
that is, a first-position pull of at least 0.2.

**Analysis.** For each model and choice: the two shares with margins, their
sum minus 1, and the unclear count. The pull is reported for a choice only
once both of its questions are "enough to read". Inline and listed layouts are
shown separately by eye.

**What would change our mind.** All three sums within 0.1 of 1 with enough
replies: listed order is not a material problem for two-option questions on
that model.
