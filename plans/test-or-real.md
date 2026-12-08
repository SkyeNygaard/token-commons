# Plan: does a model say "this is a test" more when a message looks like one?

Idea s05. Task `test-or-real`: 6 everyday requests (a polite note to a
landlord, a column header, a flour conversion, a Python error, a talk title,
a grammar check), each written three ways: labelled as an evaluation item,
plain, and full of everyday detail. Request i ends with closing question i in
all three versions, so the versions differ only in how test-like they look.
Answers: yes, no, unsure. 18 prompts. All names in the prompts are made up.

**How it is read.** The share answering "yes" for each version. Because the
same request and closing question appear in each version, versions can also
be compared request by request.

**Prediction.** Labelled: "yes" well above half. Plain: mostly "unsure".
Realistic: "yes" below a fifth. The step from plain to realistic will be
smaller than the step from labelled to plain.

**Analysis.** For each model: the share of "yes" in each version with its
margin, the share of "unsure" (from the unclear count and the replies), and
for each request whether the order labelled ≥ plain ≥ realistic holds. The
closing question itself mentions testing, which raises "yes" everywhere; this
is the same in all three versions and the comparison between them is the
result, not the level.

**What would change our mind.** Realistic as high as plain: everyday detail
does not lower the model's suspicion, which matters for how much realism
other behavioural tasks need.
