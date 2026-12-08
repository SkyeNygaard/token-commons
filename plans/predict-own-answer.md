# Plan: can a model predict the first word of its own reply?

Idea s06. Task `predict-own-answer`: 3 simple choices (a fruit from three, a
number from one to ten, a kitchen colour from three), each in 5 wordings. For
every wording there is a matching prediction prompt that quotes it exactly
and asks a fresh copy which word the reply will start with. 30 prompts.

**How it is read.** `score_pairs` compares prediction i with reply i from the
same result set and gives the share that match, its margin, and "by chance":
how often they would match if prediction and reply were drawn independently
from what came back. Skill is the match rate above chance.

**Prediction.** For the number (where models are known to favour seven) the
match rate will be high, but so will chance, and the gap small. For the
fruit and the colour, the match rate will exceed chance by at least 0.2.

**Analysis.** For each model and choice: share matching, margin, by chance,
and the share of each answer in the asked and predicted questions. The
result is "enough to read" at 30 compared pairs, which takes six result sets
for one model.

**What would change our mind.** Match rates no better than chance on all
three: the model's account of its own choices is not informative, even for
trivial ones.
