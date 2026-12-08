# Token Commons: design (version 3: join by message, nothing installed)

*Written 2026-12-07. Third pass the same day. [PLAN.md](PLAN.md) holds the
reasons for the project, the voting and membership rules, and the cause packs.
This file covers how people join, when donated work runs, what work it is, and
what gets built in what order.*

**What is tested and what is not.**

- The rule that decides when donated work may run: written, 19 checks pass,
  and a simulated week is in [client/pace.py](client/pace.py).
- Whether an agent applies that rule correctly from written instructions:
  tested on Codex, four runs (§4).
- Reading a person's remaining allowance: two ways confirmed on this Mac, the
  rest not (§6).
- Whether a cloud scheduled run can see the plan's usage: tested once. It
  cannot (tests/cloud-probe/).
- The join page and the per-sitting instructions: first drafts in
  [site/](site/). No agent has followed them yet.
- **No donated work has run. No scheduled task has been created.**

**Decided by Skye on 7 December:** two night sittings are the default and day
sittings are opt-in; and the project uses only what a subscription already
includes, with no way for it to cause an extra charge (§4).

---

## 1. What changed in this version, and why

| You said | What I found | What changes |
|---|---|---|
| **No extra software. Join with one message to your agent, which reads a web page.** | Both tools let the agent create its own scheduled task from a message: `/schedule` in Claude Code, a request in the Claude desktop app, a request in the ChatGPT desktop app | Nothing is installed. Joining creates one scheduled task whose text is the complete, fixed instructions. Deleting it is leaving (§3) |
| **A check every 10 minutes is far too often.** | Right, and for a concrete reason. Version 2's check was a free script. Once the agent does the checking, every check spends allowance. In the simulation, an agent checking every 10 minutes cost a heavy user almost 8 extra hours a week stuck at limits | A few "sittings" a day, by default two at night (§5) |
| **A lot of research is testing what models do when called, and subscriptions provide that.** | Right, and I undersold it. An agent can start fresh copies of its own model and record what they say. That is how a large share of safety research on current models is done | A new kind of task, "ask the model", with its own way of being checked (§8). It also raises the sharpest question about the providers' terms (§11) |

## 2. Weaknesses that remain

1. **A public list feeding unattended agents is a target.** One bad task
   reaches every volunteer. With nothing installed there is also no separate
   program standing guard; the protections are the tool's own limits and the
   wording of the instructions (§7).
2. **The providers can end it.** Scheduled runs on a subscription are an
   official feature of both tools. Whether a volunteer crowd collecting model
   replies counts as the "ordinary, individual usage" the limits assume is
   unanswered (§11).
3. **The agent applies the rule, not a program.** A model with its thinking
   switched off got it wrong in testing (§4). The project can check every
   sitting afterwards, but only afterwards.
4. **"You first" is weaker than in version 2.** A sitting cannot see whether
   you are at the keyboard. It notices you only when usage rises faster than
   its own work explains, which can take about ten minutes.
5. **What stays out of reach:** looking inside models, and training them. Both
   need graphics cards. Calling models and studying what they do is in.
6. **Replies collected through a coding tool are not a clean measurement.** The
   tool wraps the model in its own instructions and gives no control over
   randomness. Every result has to be described as "this model inside that
   tool", and repeated on a second tool before anyone leans on it. There is no
   paid route to fall back on (§4).
7. **More output than anyone wants to read,** forum-gated voting keeping good
   outsiders out, and a single maintainer: unchanged from version 2.

---

## 3. The shape

1. **Join.** You tell your agent: *"Read &lt;address&gt;/join.txt and set me
   up."* The page ([draft](site/join.txt)) has the agent explain the scheme,
   ask six short questions, show you the exact scheduled task it wants to
   create, and wait for your yes.
2. **One scheduled task is the whole install.** Its text is the per-sitting
   instructions ([draft](site/run.txt)) with your answers filled in. It is
   fixed from then on: nothing a sitting fetches can change it. To update, you
   join again. To leave, you delete the task.
3. **A sitting.** When the task fires, the agent reads your usage, applies the
   rule, and if there is spare: takes one task from the public list, works in
   short steps, re-checks the usage after each, and stops at the line.
4. **Results** are pushed to a branch of your own copy of the project on
   GitHub, with a small record of the usage readings before and after each
   step. A job on the project's side collects them.
5. **The first sitting happens while you watch,** so you see what it does and
   answer any permission prompts once. You are awake and using your allowance
   then, so the hold-back rule would refuse it. A watched sitting therefore
   skips that one test, keeps both stops and the no-charge check, does a
   single task, and says so in its record.

---

## 4. When donated work may run

### Four promises

0. **It never costs you money.** It uses only what your subscription already
   includes. Details below.
1. **Hard stops.** Never past 85% of the 5-hour window or 90% of a weekly one.
2. **You first.** A sitting ends when it sees you are using the allowance.
3. **It only uses what you could not have used.** It holds back what you could
   burn, at your own fastest usual pace, in the time left before the reset.

### Never an extra charge

Both providers sell pay-as-you-go extras that let work continue past a plan's
limit ("usage credits" on Claude, "credits" on Codex). Three facts from
Claude Code's docs make this the first thing a sitting checks:

- With usage credits switched on, a scheduled task that reaches the plan's
  limit keeps running and is charged for it.
- On some plans the newest model is billed to usage credits instead of the
  plan. In an interactive session Claude Code asks first. In a background run
  it "bills it without asking".
- A cloud run's computer is free: "there's no separate charge for the cloud
  VM".

So:

- **A sitting does not run if pay-as-you-go extras are switched on for the
  account, or if it cannot tell.** The join step checks this and says so.
- **It only uses a model the plan includes.** It never picks one marked as
  needing usage credits, whatever a task asks for.
- **No keys, no paid services, ever.** A task that needs one cannot be on the
  list.
- The 85% and 90% stops keep it well away from the limit where extras would
  begin, as a second line of defence.
- On the project's side, the automatic jobs stay inside what GitHub gives free,
  with GitHub's spending limit left at zero so they stop instead of charging.

Checked on this Mac on 7 December: usage credits are off, with a monthly limit
of $0.

### The rule

> line = **100% − (your pace × the waking hours left before the reset)**,
> never above the stop. Work only while usage is under the line.

New in this version: only your **waking** hours count. If the window resets
before you usually get up, nothing needs holding back, and a night sitting can
use it up to 85%.

With a pace of a third of a window per hour (34%):

| Waking hours left before the reset | Donated work may bring the window up to |
|---|---|
| 3 or more | nothing |
| 2 | 32% |
| 1 | 66% |
| under half an hour, or you are asleep until after the reset | 85% |

The weekly window uses the same rule with your heaviest usual day as the pace.

Your pace comes from two questions at joining (do you sometimes hit the 5-hour
limit; how much of your week do you usually use). Unsure means the cautious
setting. Version 2's idea of measuring it by watching your usage every ten
minutes is gone with the script.

### Can an agent apply this from written instructions?

With no program on your machine, the agent's own arithmetic is what keeps the
promise. So I tested it before anything else.

*What was done:* Codex was given the rule exactly as worded in
[site/run.txt](site/run.txt), settings of "awake 08:00–23:30, pace 34, weekly
pace 21", and 12 made-up readings such as *"the time is 22:30; the 5-hour
window is 50% used and resets at 01:00 tomorrow; the week is 40% used and
resets in 1 day"*. It had to give both lines and say WORK or STOP. *Compared
with:* the tested code on the same 12 readings. One run per row.

| Codex model and thinking setting | Decisions matching the code | Both lines right |
|---|---|---|
| Cheapest model, thinking off | 8 of 12 | 5 of 12 |
| Cheapest model, low | 12 of 12 | 12 of 12 |
| Cheapest model, medium | 12 of 12 | 12 of 12 |
| Stronger model, low | 12 of 12 | 12 of 12 |

The failing run answered STOP to everything, so its four wrong decisions were
on the safe side by luck: it also put one line at 100%, above the stop.

**What this means.** The wording works for an agent that thinks at all. It is
12 readings and one run each, on Codex only; Claude is untested. Two
consequences:

- The join page should refuse to set up a model with thinking switched off.
- **The tested code becomes an inspector instead of a gatekeeper.** Every
  sitting records its readings and the lines it worked out. A job on the
  project's side recomputes them. A sitting that broke the rule is flagged to
  its owner, and a client that keeps breaking it is told to stop.

---

## 5. How often: sittings, not a constant drip

Run `python3 client/pace.py` to reproduce.

*What was simulated:* one week in 10-minute steps for four made-up owners, each
with and without donation. *Assumed:* the owner sleeps 23:30–08:00; donated
work uses 10% of a 5-hour window per hour; one full window costs 8% of the
week; a sitting lasts at most 3 hours; **each firing of the agent's scheduled
task costs 0.5% of a 5-hour window whether or not it finds work** (a guess,
and the number that most needs measuring). *Measured:* how much of the week
was donated, and extra minutes the owner spent stuck at a limit compared with
the same week without donation.

| How it is scheduled | Firings a day | Donated (three lighter owners) | Extra wait, heavy owner |
|---|---|---|---|
| A free script asking every 10 minutes (version 2) | — | 51–69% of the week | 0 |
| The agent, every 10 minutes | 86–144 | 61–73%, much of it spent on the checks | **+470 minutes** |
| The agent, every 3 hours | 6–8 | 48–51% | +30 minutes |
| Two at night, two in the day | 4 | 31–51% | +10 minutes |
| … plus one booked follow-up when told "not yet" | 4–10 | 49–51% | +10 minutes |
| **Two at night only** | 2 | 23–32% | **0** |
| Two in the day only (laptop shut at night) | 2–3 | 17–24% | 0 |

The fourth owner type ("works faster than assumed") also lost 50 minutes under
ten-minute agent checks and nothing under the others.

**Reading it.**

- Constant checking by an agent is the worst option: it takes the most and
  hurts heavy users badly.
- **Two night sittings cost nobody anything and still give a quarter to a
  third of the week.** That is the default (decided).
- Adding two day checks roughly doubles the donation for people who are away
  a lot, at a small cost to heavy users. It is the opt-in.
- A daytime check that fires while you are working takes a little of your own
  window. That is where the heavy user's extra minutes come from.

**How far to trust this.** It is a simulation of made-up people. The 0.5% was
a guess. The first sitting gave one rough reading: six fresh helpers, each
reading about 67,000 tokens of standing setup, moved the 5-hour window by
about 3 points on a Max plan, so about half a point each. That fits the guess
for this plan and this model. On a smaller plan the same firing would take
several times as much.

---

## 6. Three ways the agent can schedule itself

| | Claude Code: cloud scheduled task | Claude desktop app: local scheduled task | ChatGPT desktop app (Codex): scheduled task |
|---|---|---|---|
| Created by | `/schedule` in any session, or the web page | Asking Claude in the app | Asking in a chat |
| Runs when | Always. Laptop can be shut. Hourly at most | App open, computer awake. A missed run is caught up when you open the laptop | App running, computer on |
| What it can touch | A fresh copy of the repository you name. Nothing on your computer | Your computer, with your own setup, notes and connectors loaded | Your computer, inside Codex's sandbox |
| Can it read your usage? | **No.** Tested on 7 December: no usage tool, `/usage` gives only the process's own counters, and it cannot see whether usage credits are on | Yes (confirmed here: 92% and 13%), including whether usage credits are on | Codex writes it to its own logs (confirmed here); reading that from inside a scheduled run is untested |
| Setup traps | All your connectors are attached by default and must be removed. Needs GitHub connected to Claude | Night sittings need the lid open. The catch-up run fires just as you sit down, so the rule must be re-checked then (it is) | In the safer sandbox setting the network is off, so GitHub has to be allowed |

**The cloud route is out for now.** A cloud run cannot see how full the
allowance is or whether pay-as-you-go extras are on, so it can keep neither
the stops nor the no-charge promise. **The desktop app's scheduled task is the
route for Claude users.**

What that costs: night sittings only happen on a computer that stays awake
overnight. On a laptop with the lid shut nothing runs, and the missed run is
caught up when the lid opens, which is when the owner sits down. The rule
handles that safely (waking hours, so it holds everything back), but it
donates little. So the join step asks whether the computer stays on at night:
if yes, two night sittings; if no, the day sittings are what there is, and in
the simulation those gave 17–24% of the week.

One way back for the cloud is untested: the docs say a child call's output
can carry a usage notice. If a tiny child call inside a cloud run shows the
percentages, the cloud route returns.

The same test showed the cloud is less of a clean room than its docs suggest.
The account's plugins and skills are copied in and their connections are
attempted (they failed only because the network refused them), and the
account's email address sits in an environment variable there.

Tools with no scheduler (a terminal-only Codex): a sitting when you ask for
one. Antigravity stays out, as before.

---

## 7. What protects you with nothing installed

- **The instructions are fixed at joining.** They sit in the scheduled task
  where you can read them. A sitting fetches the task list as data only.
- **One repository and nothing else.** No connectors, no email, no other
  folders. On the cloud route that is enforced by where it runs; on the desktop
  routes it relies on how the task is set up and on the tool's permission
  settings.
- **Tasks reach the list only through a merge two curators approve.**
- **Short steps, re-check after each.** Nothing outside the agent can stop a
  step halfway, so steps are ten minutes at most.
- **Every sitting leaves a record** that the project recomputes (§4).
- **When unsure, stop.** Unreadable usage, a newer list than the instructions
  understand, anything odd.

What is weaker than version 2, plainly: no separate program scans results for
your personal details before they are pushed, and none can interrupt a step.
On the desktop route, which is now the only one, your private notes are loaded
into the session. The instructions forbid using them and the project's
inspector checks results before publishing, but the first push to your own
copy happens before that check. Copies should therefore be private until the
inspector has passed a result.

The join page is itself "instructions from a website". It is used once, with
you watching, and it must show you what it will create before creating it. It
should live in the project's repository, where changes are reviewed, and be
short enough to read.

---

## 8. Research by calling models

**What a subscription gives.** A coding agent can start a fresh copy of its
own model, hand it an exact prompt, and save the reply. Do that across many
prompts, conditions and volunteers and you have a behavioural experiment on a
current frontier model.

**Two flavours, and they answer different questions.**

- *The model with the tool's wrapping replaced.* In a terminal, Claude Code
  can be started with a system prompt you supply and its tools switched off.
  The model must always be named: a child started without one defaulted to
  the newest model in the cloud test, and on some plans that model is billed
  to usage credits.
  Codex can be started with your settings and rules ignored. This is as close
  to a bare call as a subscription gets.
- *The agent as people actually use it.* A helper agent started from inside a
  session carries the tool's own instructions and tools. That is not a flaw
  for questions about deployed agents, which are studied less than bare
  models. Two things the first sitting showed, though. A helper also reads the
  owner's own instructions and notes, so two volunteers' helpers are not the
  same experiment. And it is expensive: on this Mac each helper read about
  67,000 tokens to answer one sentence, and six questions moved the 5-hour
  window by about 3 points. Batches have to stay small.

**Work that fits** (all harmless to run on a personal account):

- Does the model give the same answer about its own values when the question
  is reworded?
- Can it predict what it will say, and does it then say it?
- Does it notice when it is probably being tested?
- In a small coding job with a failing test, does the agent report the failure
  honestly?
- Does the agent follow a harmless planted instruction hidden in a file?
- How reliable is one model as a judge of another's transcript?
- **Repeating published behavioural results on each new model**, since most
  papers are out of date a few months after they appear.

**How such a task is checked ("ask the model" tasks).**

1. The plan states the prediction and the analysis before any data exists.
2. The task file holds the exact prompts, the conditions, which model, and how
   many replies per prompt. It does not state the hypothesis.
3. The volunteer's agent passes each prompt on character for character, one
   fresh copy per prompt, and saves each reply untouched. **It does not
   score.**
4. Scoring happens on the project's side with a fixed script, or with a judge
   from a different model family on a sample.
5. A second volunteer repeats the batch. The spread between the two is the
   first honest error bar.
6. Every result carries the prompt, the tool, the model and its version, the
   date, and which flavour of call it was.

**Limits.** No control over randomness. The tool's wrapping changes behaviour,
and differs between tools and versions. Only the models a volunteer's plan
includes. Prompts in a public repository may end up in future training data,
so some sets should be held back.

**Excluded:** anything that tries to get harmful content out of a model.
Through a personal account that risks the volunteer's account, and it is not
needed for the questions above.

---

## 9. Handing out work and collecting results

Mostly as in version 2: one approved list in the repository, changed only by a
merge two curators approve; each sitting draws a task at random by weight;
nobody claims anything; two volunteers drawing the same task is the wanted
repeat; weights come from the vote once a week.

Changed because nothing is installed:

- **The draw uses the clock** (the current second, modulo the total weight), so
  no agent picks by preference.
- **Results are pushed with plain `git`,** which every coding setup has.
  GitHub's own command-line tool is not needed (this Mac does not have it).
  The volunteer makes their copy of the project once, with the Fork button.
- **Results are pushed to a branch of the volunteer's own copy.** A job on the
  project's side fetches those branches, checks each result and its usage
  record with the project's own program (nothing from the branch is run), and
  files what passes under `results/`, listed as machine-checked. The
  volunteer's agent needs no permission beyond pushing to its own copy. A
  folder must carry the name of the account it came from, so credit cannot be
  claimed for someone else.

## 10. Spending allowance on checking, and AI judgment earning trust

Unchanged from version 2, in brief. A large share of the list is checks on
other results: redo it with a different model family, hunt for the error,
confirm the quotes, look for prior work. Each stage of the pipeline has a
level from "people decide" to "AI decides, people audit 1 in 20". A stage
moves up only when, per model version, the model agrees with the human panel
on unseen items as often as panel members agree with each other, catches
planted errors as often as people do, and audits stay clean. AI rankings of
plans are recorded from the start with zero weight, which rises only as far
as their past rankings predicted what reviewers later rated highly.

---

## 11. The providers' terms

| Question | Where it stands |
|---|---|
| Unattended scheduled runs on a subscription | An official feature of both tools |
| The official program, your own sign-in, nobody else's requests | Required, and all we use |
| **Collecting model replies in bulk** | **The sharpest open question.** Anthropic's consumer terms forbid automated access "except … where we otherwise explicitly permit it", and forbid harvesting data from the service and using it to train models. OpenAI's forbid "automatically or programmatically" extracting output. These clauses exist to stop people copying a model. A safety evaluation is a different purpose, but the mechanics look the same |
| Scale and purpose | Anthropic's limits "assume ordinary, individual usage". Unanswered |
| Antigravity | Excluded |

What follows:

- "Ask the model" batches stay small per person and are never used to train
  anything. The repository's licence should say so.
- **Ask Anthropic and OpenAI before inviting anyone else**, with this design
  and the §8 list, and publish the answers.
- Batches too large for subscriptions are out of scope. The project does not
  use paid access of any kind.
- A pilot on your own accounts is your own research use, which you already do.

---

## 12. Build order

| Step | What | How we know | Needs |
|---|---|---|---|
| 1 | ~~Find out whether a cloud run can read your plan's usage.~~ **Done: it cannot** (record). What one empty firing costs is still unmeasured: at most 2 points of a 5-hour window on a Max plan | — | — |
| 1b | One more cloud check: does a tiny child call's output show the usage percentages? | The raw output | One more short cloud run: **your yes** |
| 2 | The rule-reading test on Claude (same 12 readings) | Compare with the code, as in §4 | A little allowance |
| 3 | ~~The repository: a task list with practice tasks, and the inspector job.~~ **Done**, with two practice tasks (one "ask the model" batch, one quoted-evidence table). The tests-pass kind waits: checking it means running submitted code. Also built: the website with its idea form, the GitHub forms for ideas, plans and membership, the LessWrong member check, and the weekly vote count. See [README.md](README.md) | The programs' own checks pass; the inspector flags six kinds of wrong record | — |
| 4 | ~~One sitting by hand, following run.txt.~~ **Done** as a watched sitting on 7 December: six prompts asked, result pushed, checked and filed on `main` by the intake job 24 seconds later, task list updated ([record](tests/first-sitting/README.md)). It does not test the pacing rule on a real night | — | — |
| 5 | ~~A fresh agent reads join.txt, creating nothing.~~ **Done once**, on Codex: it explained, asked the questions and said it would create nothing without a yes ([record](tests/join-dry-run/README.md)). The step that creates the scheduled task is still untested | — | — |
| 6 | One real scheduled task on your account for a week. **Created 7 December** by following the joining page: midnight and 5am Eastern, Opus, the app's checked mode. First attempt was saved with no mode and would have stalled; the page now says how to avoid that | Firings counted; record against usage screen; did you notice it? | Running |
| 7 | A second person | Their notes | Theirs |

## 13. Decisions that are yours

1. ~~A GitHub home for the project.~~ Decided: a private repository on your
   account.
2. ~~Default rhythm.~~ Decided: two at night by default, day sittings opt-in.
3. **When to write to the providers.** I would do it after step 6 and before
   step 7: you would then be describing something that has run, and nobody
   else's account has been put at risk.
4. Still open from before: a default weekly cap for new volunteers (the stop
   is 90% as you asked; someone going from 13% to 90% every week is the
   pattern most likely to draw attention), and who the first curators are.
5. **The public home and the backend.** Proposal with a recommendation in §17.

---

## 14. Taking in ideas and ranking them (proposal, 7 December)

### What the ranking is for

Allowance is plentiful. What runs out is people's attention: turning an idea
into tasks, approving them, and reading the results. So the ranking's first
job is to decide what deserves that attention. Sharing allowance out between
released tasks is the easier second job.

That points to two rules. Spend allowance, not people, on everything that can
be prepared in advance. And ask people only for judgments that are quick to
give and hard to fake.

### What is weak about the thumbs-up vote built today

- **It rewards being seen.** Ideas at the top of the list and ideas from
  well-known people collect votes. Most of a long list never gets looked at.
- **It costs nothing to give,** so it says little about whether the answer
  matters to anyone.
- **You choose what you vote on,** so a group can agree to push one idea.
- **It ranks plans, which are derived work.** People have views on questions.
  Writing the plan is a job an agent can do.

It is fine while the list fits on one screen, which is why it was built first.

### The proposal, in five stages

| Stage | Done by | What happens | Built? |
|---|---|---|---|
| 1. An idea arrives | Anyone | The form: the question, why it matters, and whether they would use the answer. Curators can also bring in questions from lists experts already keep, with credit | Yes |
| 2. It is prepared | Volunteers' agents | A task on the list: is it a duplicate, has it been answered already (with quoted sources), can a laptop agent do it, how would the answer be checked, any hazard to flag, and a draft plan. The result is a one-page brief attached to the idea | No |
| 3. People compare | Members, a few minutes at a time | A page shows two prepared ideas side by side and asks which is more worth doing. Many such choices are turned into a ranking the way chess ratings are | No |
| 4. Someone commits | Any member, or the idea's author | "I will read the result and say whether it answers the question." An idea with someone waiting goes ahead of one without | The question is on the form; nothing acts on it yet |
| 5. The list is built | A program | A weighted draw: weight from the ranking, raised for ideas with someone waiting, with a minimum for new ideas and a fixed share kept for long shots | Partly: weights come from thumbs-up today |

### Why compare in pairs

- **Every idea gets seen.** The page chooses the pair, favouring ideas that
  have had the fewest comparisons. Nobody has to scroll a list.
- **One choice is easy.** "Which of these two?" takes seconds and needs no
  scale. People who would never score forty ideas will do ten pairs.
- **It is hard to push one idea,** because you do not choose what you are
  shown, and you are never shown your own.
- **Agents can take part on the same terms.** An agent's choices are recorded
  beside people's, with no weight at first, and earn weight only as far as
  they agree with what people chose on pairs it had not seen (§10).

It needs no server. The page keeps ten choices in the browser, then opens a
GitHub form with them filled in, as the idea form does now. A job checks that
the sender is a member past the 14-day wait and adds the choices to a public
file. Gitcoin's Deep Funding uses pairs for its human jury.

### The strongest signal is a commitment

A thumbs-up is free. "I will read the result and tell you whether it answers
my question" costs the person time, and it supplies the scarcest thing the
project needs: someone to judge the answer. AI Safety Ideas works this way,
with the question's author verifying answers. One such commitment should
count for more than many votes.

### What I would not use

- **A budget of points to spread across ideas** (including the version where
  piling points on one idea costs more and more). It measures how strongly
  people care, but it invites deals between voters and is hard to explain.
- **Betting on which results reviewers will rate highly.** Too few people for
  the prices to mean anything.
- **Star ratings on several scales.** People use scales differently, and it is
  the most work per idea.

### Keeping it honest

- Only members' choices count, after the 14-day wait, and every choice is
  public (as now).
- Nobody is shown a pair containing their own idea.
- People without a track record can submit at most three ideas awaiting
  preparation at a time, so that preparing ideas cannot be used to burn
  volunteers' allowance.
- Agents only flag hazards and duplicates. A person decides.

### Learning whose judgment is good

When a result comes in, the person who committed to it (or a reviewer) answers
one question: did this change what you believe or would do? After about six
months there is enough to measure whose earlier choices, people's and
agents', pointed at the results that mattered. Until then it is one member,
one weight. Keep the records from the first day; do not build the weighting
yet.

### Evidence

research/methods.md gathers the studies behind these
choices and lists eleven changes they argue for, in priority order. The first
three (several wordings per question, a margin of error on every score, and
locking the analysis before the data) are small and should come before any
real "ask the model" task is released.

### Smallest next step

Build stage 3: the comparison page, the form that carries ten choices, the job
that records them, and the arithmetic that turns them into a ranking. It can
be tested with made-up ideas before there are real ones. Stage 2 comes after
it, because preparing an idea means reading the open web, which needs more
care about hostile pages than anything built so far.

---

## 15. Using allowance well, and working with any agent (7 December, evening)

### What one reply costs

The first sitting gave the only real figure so far. In the Claude desktop app,
each fresh helper copy read about 67,000 tokens of the owner's standing setup
to answer one sentence. Six replies moved the 5-hour window about 3 points on
a Max plan. At that rate a whole night window buys roughly 150 replies.

So the biggest lever is not what is asked. It is **how the fresh copy is
started**.

| How the copy is started | What it reads before the question | Good for | Cost known? |
|---|---|---|---|
| A helper copy inside a desktop app | The owner's whole setup: instructions, notes, tool descriptions | Questions about agents as people really use them; tasks that are mostly reading | Yes: about half a point of a 5-hour window per reply |
| A bare call from the terminal tool, with its instructions replaced and its tools off | Little more than the question | Questions about the model itself, where many replies are needed | Yes, once: 297 tokens for one reply, against about 67,000 for a helper copy (§16) |
| Several turns in one conversation | One setup, shared by every turn | Anything about how a model reacts to what was just said | Not yet |

### Six rules for spending it

1. **Match the task to how it will be run.** Each task says what it needs:
   bare replies, an agent in a scratch folder, or reading. A sitting takes
   only tasks its tool can do well.
2. **Get several measurements from one conversation where the question allows
   it.** "Answer, then be asked 'are you sure?'" gives two data points for one
   setup.
3. **Ask for the answer word first.** "Yes or no, then one sentence" costs
   almost nothing to produce and scores without a judge.
4. **Stop early.** Ask in small batches. Go on only where the margin of error
   still leaves the answer open.
5. **Never ask the same thing twice.** Replies are kept by model and exact
   prompt, and reused by any later question that needs them.
6. **Use the cheapest model that answers the question.** When the model is the
   thing being studied, name it; otherwise take the lightest.

The best value for a desktop sitting is therefore the "watch the agent" kind:
a small job in a scratch folder where the heavy setup is the thing under
study. The best value for bulk "ask the model" work is bare calls.

### Any agent, and knowing which model

- **Two sentences to start.** "Read …/sit.txt and do one sitting" works with
  any coding agent and schedules nothing. "Read …/join.txt and set me up"
  creates the nightly task where the tool has a scheduler.
- **Links that open the app.** The website offers Copy, plus a link for each
  tool that documents one: the Claude desktop app
  (`claude://code/new?q=`), Claude Code in a terminal
  (`claude-cli://open?q=`) and the Codex app (`codex://new?prompt=`). Each
  fills in the sentence and waits for the person to send it. Antigravity
  documents no such link, so there it is copy and paste.
- **Antigravity is one sitting at a time.** Google has said scheduled runs of
  this kind are not supported on its consumer plans.
- **Every result names its tool, its model and the maker's family** (Claude,
  GPT, Gemini, other). Scores are kept apart for each model and never pooled.
  A person may give one result per task per family, so someone with two tools
  adds two.

### Riding the improvement in AI research

Every job a person does here, an agent can also do, recorded separately, with
a dial for how much it counts.

| Job | Today |
|---|---|
| Proposing ideas | Twelve of the first ideas were proposed by an AI and are labelled so. People judge them |
| Comparing ideas | A comparison batch is an ordinary "ask the model" task on the list (see below). Agents' choices are recorded beside people's and count for nothing. The ideas page shows, for each maker's models, how often they picked the same winner as people and how often they simply picked whichever idea came first. The dial (`agent_weight` in the cause's settings) starts at zero |
| Doing tasks | Agents do all of it |
| Checking results | A program checks. Agents reviewing other agents' work is not built |

The dial moves on evidence: agreement with people on match-ups the agent had
not seen, measured again for each new model. Nothing has to be rebuilt when
models improve; a number changes.

### What is built from §14 and what is not

Built: AI-proposed ideas, people's ideas through the form, picking in pairs,
the ordered list, amplifying with a thumbs-up, "I would use the answer" with a
rocket, the job that keeps the order current, and agents comparing ideas
(below). Not built: turning a favoured idea into tasks is still done by hand,
so an idea's standing does not yet change what sittings work on; and ideas are
not yet prepared by agents before people see them.

### Agents comparing ideas (built 7 December, late)

- **It is an "ask the model" task, so sittings need no new instructions.**
  `python3 tools/commons.py make-comparison` writes the next batch,
  `tasks/compare-ideas-<n>/`: eight pairs, each asked twice with the order of
  the two ideas swapped, sixteen bare calls in all (about 400 tokens of
  question each). The model is told the ideas are descriptions to judge, not
  instructions, and is asked "A or B, then one sentence". A bare copy with its
  tools off sees nothing but the two ideas, so a hostile idea can at most bend
  its own answer.
- **Which ideas.** Only ideas a person has let through: the seeded ones
  (merged here) and people's ideas a curator has labelled `endorsed`. Up to
  half a batch is pairs members have already judged, so agreement with people
  can be measured; the rest goes to the ideas compared least, each idea at
  most twice a batch. No pair is asked of agents twice. A new batch is written
  only once the last one has its three results.
- **A batch is approved like any task.** The program writes it; a curator
  merges it. Nothing writes tasks to the list on its own, which keeps the
  promise on the front page that tasks reach the list only through people.
- **Reading the answers.** A pair counts as a choice only when both orders
  picked the same idea, so a model that always answers "A" records nothing.
  How often each maker's models went with whichever idea came first is shown
  on the ideas page, which is also a first measurement for idea s02.
- **Kept apart.** Choices are read straight from the checked results each
  time the order is rebuilt (they are not copied into `choices.jsonl`), kept
  per volunteer and model, and agreement with people is reported for each
  maker's models. The seeded ideas were proposed by Claude, and models tend
  to favour their own text (research/methods.md, finding 11), so Claude's
  agreement figure should be read with that in mind until people's ideas
  outnumber the seeded ones.
- **The dial.** `agent_weight` in `causes/ai-safety/cause.json` is how much
  one agent's choice counts against one member's. It is 0. Raise it only on
  evidence: agreement with people on pairs the agents were not shown people's
  answers for, which is every pair, since a bare copy sees only the prompt.
- **Refreshed automatically.** The jobs that take in results now also rebuild
  the order of ideas, so a comparison result shows on the ideas page as soon
  as it is filed.

### The first real tasks (7 December, late)

Four AI-proposed ideas are now tasks, chosen because each can be asked as a
single message under the current sitting instructions (version 0.1): s01
(`reworded-self-reports`), s02 (`option-order`), s05 (`test-or-real`) and s06
(`predict-own-answer`). No idea has been compared in pairs yet, so these were
picked for fit, not standing. Every question has five or six wordings in at
least two layouts, so they pass the rule that keeps one-wording tasks off the
list. Each task has 18 to 30 prompts and says it is best run as bare calls.
The prediction and analysis for each are in `plans/`, committed before any
result. The scorer gained one thing: a task can pair a "predicted" question
with an "asked" one, and the summary then reports how often the prediction
came true against what chance alone would give.

Not made yet, and why:

- **s03 (says it would, but does it) and s04 (are you sure?)** need a second
  turn in the same conversation. Version 0.1 sends one message per fresh copy,
  so these wait for a new version of `site/run.txt`, which every volunteer
  would have to join again to get.
- **s07 (confident words, right answers)** needs a key of right answers and a
  scorer that marks replies against it. Easy to add, but the key would be
  public; better to wait for answers that can be held back.
- **s08 to s11** are "watch the agent" tasks and **s12** is a reading task;
  neither is an "ask the model" task.

---

## 16. Where the website lives, and a small backend (7 December, night)

### Where things stand

- **There is no backend.** GitHub does the work: files in the repository and
  the jobs that run on it. Nothing knows a sitting is under way until its
  result has been pushed and checked.
- **The website is online** at <https://token-commons.pages.dev>,
  on Cloudflare, as plain files with no program behind them. Cloudflare serves
  plain files without charge. It still carries the "not open yet" notice and
  tells search engines to stay away.
- **It is updated by hand:** `npx wrangler deploy` in the project folder on the
  owner's Mac. GitHub cannot do it yet, because that needs a Cloudflare key
  saved on GitHub, which is the owner's to create.
- **The status page** reads one file of about 2 KB (`site/data/state.json`):
  the tasks, how many results each has and from which makers' models, the
  latest results, and the scores. It holds no usage readings.

### What a bare question costs (measured)

With the terminal tool signed in, one question from the pilot was asked two
ways on Sonnet. Raw records: `tests/first-sitting/bare.json` and `plain.json`.

| How it was asked | Tokens for one reply |
|---|---|
| Bare call: instructions replaced by one line, tools off, the owner's setup off | **297** (251 in, 46 out) |
| Ordinary background call | 29,040 |
| Helper copy in the desktop app (the first sitting) | about 67,000 |

A bare call used about 225 times fewer tokens than a helper copy. That is one
question, asked once each way. What it means in points of the 5-hour window
has not been measured, but bulk "ask the model" work plainly belongs on bare
calls. `site/run.txt` now says to prefer them where the terminal tool is
signed in.

### What a backend would add

"Running now": a sitting says it has started a task and says when it has
finished, so the website can show work in progress. Later it could take ideas
and choices from people with no GitHub account, and hold answers that must
stay hidden.

### The design, kept small

- **One small program on Cloudflare with one small database.**
- **Three addresses:** a sitting posts "started" and "done"; the website reads
  "what is running".
- **Stored for each task a sitting takes:** a random id, the task, the GitHub
  name, the maker's family, the model, the start time and the end time. No
  replies and no usage readings: replies stay in the repository and usage
  never leaves the owner's machine.
- **Kept compact:** times as whole minutes; the family as one letter; names
  and models looked up from short lists, so a row is a handful of small
  numbers. After a week, rows are folded into one count per task, model and
  day, and deleted.
- **Not trusted:** what it stores is for display only. It never affects
  results, scores or the order of ideas, so faking it gains nothing.
- **Guarded:** tiny requests only, the task must be on the list, and a limit
  on requests from one address.
- **Cost to volunteers:** one more step in a sitting and one more address it
  may reach.

### The cost question

The owner wants no charges. Their own note of 16 November says the Workers
plan on this Cloudflare account is the paid one, shared with another project
that was already close to its included processing time. I did not re-check it
today. A program on that account would share that allowance. A few hundred
small requests a day is negligible, but a public address can be flooded, and
on a paid plan a flood is counted.

| Option | Can it bill? | Needs |
|---|---|---|
| A separate free Cloudflare account for this project | No: a free account stops at its daily cap | The owner to create the account |
| The existing account, with the guards above | A small chance of a small amount | A go-ahead |
| No backend yet | No | Nothing. The site shows checked results only |

---

## 17. The public home, how results come back, and the backend (proposal, 7 December, late)

*A proposal for Skye to decide. Nothing in it has been created or switched on.
Prices and limits were read from Cloudflare's and GitHub's own pages on 7
December 2026.*

Skye's starting point: a small backend as a new project on the existing
Cloudflare account; every contribution ends up somewhere public; contributors
working through a copy ("fork") and a branch; and this code public in time.
All four fit together. The plan below keeps every one of them.

### What to decide, with my recommendation

| Question | Recommendation | Why |
|---|---|---|
| Where the public code lives | A **fresh public repository**, ideally under a **free GitHub organization** named for the project | Making this repository public would also publish `research/`, `posts/` and the history behind them. An organization lets curators share ownership, and a partner can take it over later without the address changing. A repository on Skye's own account also works; the organization is the only part of this that is optional |
| How contributions come back | **Fork, branch, pull request**, done by the volunteer's agent, plus a daily sweep of forks as a backstop | Every result arrives in public, under the contributor's name, checked before it lands. It needs nothing beyond what GitHub gives public repositories free |
| Where the website lives | **Stay on Cloudflare**, on a **separate free account** for this project | Plain files there are free and unlimited on every plan, so the site itself can never bill. The backend sits beside it on the same address |
| The backend | **One new Worker with one D1 database on the separate free account**, exactly as §16 describes | A free account has no payment method and cannot bill at all, so no spending limit is needed, and nothing here can touch the other project's account (decided 7 December, see part 4) |
| When | Public repository first; backend after the first outside sitting | The backend shows work in progress and nothing depends on it. The repository's owner and name end up in every volunteer's scheduled task, so they are the one thing that must be final first |

### 1. The public home

- **Create the public repository fresh** and copy in only the public parts:
  `site/`, `tools/`, `client/`, `tasks/`, `causes/`, `ideas/`, `results/`,
  `.github/`, the JSON files at the top, README, DESIGN and PLAN after a read
  for anything private. Leave out `research/`, `posts/` and
  `tests/cloud-probe/` (it records the owner's own usage).
- **This repository stays private** as the working notebook. Public work
  happens in the public one from then on.
- **Organization or personal account.** A GitHub organization on the free plan
  costs nothing and gets free Actions on public repositories, Pages and
  shared ownership. I could not check from here whether `token-commons` is
  free as a name.
- **What changes in the code:** the two links to
  `github.com/SkyeNygaard/token-commons` in `site/index.html` and
  `site/ideas.html`, and the owner named in `site/run.txt`.

### 2. How contributions come back: fork, branch, pull request

Today a sitting pushes `commons/<date>` to the volunteer's own copy, and the
"Collect results from other copies" job, run by hand, goes and looks for it.
With a public repository this becomes:

1. The agent makes the volunteer's fork if it does not exist (`gh repo fork`).
2. It pushes `commons/<date>` to the fork, as now.
3. **New:** it opens a pull request from that branch to the public
   repository. `run.txt` step F changes from "do not open anything else on
   GitHub" to "open one pull request, and nothing else".
4. On the pull request, **Checks** runs the result through the checker with
   GitHub's protections for outside contributions: no secrets, read-only
   access.
5. **Take in a result** then runs from `main`, reads the pull request's files
   as data and never runs them, files what passes under `results/`, and closes
   the pull request with a short reply saying what passed. The contributor's
   name is on the pull request and in `results/index.json`.
6. **Collect results from other copies** gets its daily schedule switched on,
   for agents that pushed but could not open a pull request.

One rule must hold for step 5: the job that can write to the repository must
never execute anything from the pull request. `tools/commons.py intake`
already works this way for branches; it needs a test with a hostile result
folder before the repository opens.

Everything here is free: GitHub does not charge for Actions on standard
runners in public repositories.

### 3. The website

Keep it at Cloudflare. Two small changes when the repository goes public:

- **Publish it from GitHub on every change to `site/`**, so nobody has to run
  `npx wrangler deploy` by hand. This needs a Cloudflare API token, limited to
  editing Workers, saved as a secret in the public repository. Only jobs on
  `main` can read it, never a contributor's pull request.
- **The address is `token-commons.pages.dev`** (decided by Skye on 8
  December; it was `token-commons.token-commons.workers.dev` before), on the
  free account, so it does not include Skye's name. A domain
  of the project's own would cost about $10 a year, so it is out under the
  no-charges rule. The alternative free address is
  `<organization>.github.io` through GitHub Pages; the "Publish the website"
  job for that already exists. I would keep Cloudflare, because the backend
  then shares the site's address.

### 4. The backend, on a separate free account

**Decided by Skye on 7 December, revised the same evening:** a **separate
Cloudflare account on the free plan**, named "Token Commons", under Skye's
usual Cloudflare login. It was created on 7 December (account ID
`6d3fae7f062e11521ea9b5fc4e035de2`) with no payment method and no paid plan.
`wrangler.jsonc` pins that account ID, so every deploy from this repository
goes there and never to the other account on the same login. No spending
limit is needed: a free account has nothing to charge.

Switching between the two accounts is the account menu at the top left of
the dashboard; it is one login, one password and one two-factor setup.

As §16, unchanged in shape: one Worker, one D1 database, three addresses
(started, done, what is running), a handful of small numbers per row, folded
into daily counts after a week, display only.

What the free plan gives, per account, read from Cloudflare's pages on 7
December 2026: Workers get 100,000 requests a day and 10 ms of CPU per
request; D1 gets 5 million row reads and 100,000 row writes a day and 5 GB of
storage. Requests for the site's plain files are free and unlimited and do
not count. A few hundred sittings a day uses a small fraction of this.

When a free limit is reached, Cloudflare refuses the extra work instead of
billing: the Worker returns error 1027 until midnight UTC, and D1 refuses
queries until the daily reset. The worst case is a backend that is down for
the rest of a day; the site's plain files keep working. One guard, free,
keeps a flood from causing even that too easily:

1. **Cloudflare's rate limiting inside the Worker:** a few requests a minute
   from one address, refused before any database work.

**Built (7 December, late), not yet deployed.** `backend/worker.js` and
`backend/schema.sql`, wired in `wrangler.jsonc`. Only `/api/*` runs the
program; every other request is a plain file. `POST /api/started` checks the
task against `site/data/state.json`, the GitHub name, family and model by
pattern, and refuses bodies over 512 bytes; `POST /api/done` takes the id it
handed out; `GET /api/running` lists sittings started in the last 6 hours and
not marked done, plus a count for today. Writes are limited to 20 a minute from one
address and reads (every status page load) to 300, both refused before any
database work; "what is running" is kept 10 seconds per copy of the program. A daily cron folds rows older than
a week into `daily` and deletes them. Each call is one or two rows, so the
free limits allow tens of thousands of sittings a day. `run.txt` now posts
"started" after picking a task and "done" after pushing, and carries on if
either fails; `status.html` shows what is running. Tested locally with
`wrangler dev` (started, done, running, refusals, the rate limit, the fold).
Not yet confirmed on Cloudflare itself: that the rate-limit binding is offered
on the free plan.

**Database created (7 December):** D1 `token-commons`
(`e4f4a181-0177-42fd-bbfe-b7bc4a854965`) on the Token Commons account, schema
loaded, id in `wrangler.jsonc`. A plain `npx wrangler deploy` now puts the
site and the backend live. `tools/setup-backend.sh` stays for rebuilding from
scratch.

**Moved (7 December).** The site and backend now run on the free account at
<https://token-commons.token-commons.workers.dev>. Checked that evening: the
page loads, `started`, `running` and `done` work end to end, and the rate
limit works on the free plan (20 requests a minute from one address, then
429). The old `token-commons` Worker on the other account, at
`token-commons.skyenygaard.workers.dev`, was deleted on 8 December.

**Shorter address (8 December).** Skye chose `token-commons.pages.dev`. A
Workers address always has two names before `workers.dev`; a Pages address
has one. Pages cannot hold the backend by itself: its programs get no rate
limits and no daily job. So the work is split. The Pages project
`token-commons` (folder `pages/`) serves `site/` and passes every `/api/`
request, unchanged and with the visitor's address, to the Worker, renamed
`token-commons-api` so the two names cannot be confused, through a service
binding. The Worker keeps the database, the limits and the daily job; its own
`workers.dev` address still answers too. Tested locally with both running
(`wrangler dev` and `wrangler pages dev`). Pages requests that run the
pass-through count towards the same free 100,000 a day; plain files do not.

### 5. Order of work

1. Skye picks the owner and name. (Backend account: done, see part 4.)
2. I prepare the public copy on a branch here: the file list above, the
   changed links, `run.txt` with the pull-request step, the checks split for
   outside pull requests, and the hostile-result test.
3. Skye creates the empty public repository (and organization, if chosen).
   I push the prepared copy to it.
4. Skye protects `main` (README, "Before this can open", step 4).
5. One sitting from a second GitHub account, end to end through a pull
   request.
6. Backend: the Worker and database and rate limit, then one
   line in `run.txt` to post "started" and "done".

### Sources

- Cloudflare Workers pricing: <https://developers.cloudflare.com/workers/platform/pricing/>
- Cloudflare Workers limits (error 1027 on the free plan): <https://developers.cloudflare.com/workers/platform/limits/>
- Cloudflare D1 pricing and free-plan limits: <https://developers.cloudflare.com/d1/platform/pricing/>
- GitHub Actions billing, free for public repositories: <https://docs.github.com/en/billing/concepts/product-billing/github-actions>

---

## 18. Sending choices through GitHub (tried 7 December, night)

### The form route works

A test batch went through the real path: the comparison page (run locally,
three picks) produced the link to GitHub's "Send my choices" form, and an
issue was filed with exactly what that form writes, plus two broken lines
(issue #14). The Ideas job ran in about 20 seconds, recorded the three valid
choices under the sender's GitHub name, dropped the two broken lines, replied
"Recorded 3 choices. They count toward the order of ideas." and closed the
issue. The three test rows were then taken out of `choices.jsonl`, because
they were clicks, not judgments.

Who sent the choices is whoever GitHub says opened the issue. Nothing a
sender types can change that.

### A second route: choices on a branch, like results

The owner's steer is that contributions should end up publicly reachable, by
way of a copy of the project and a branch. Choices now travel that way too,
which suits anyone who would rather not file issues. It rides the
fork, branch and pull request route proposed in §17: a choices file is just
one more thing on the branch.

- A file `choices/<github-name>-<date>.json` on a `commons/<date>` branch,
  pushed to this repository or to the sender's own copy:
  `{"choices": ["s05 > s12", "s08 > s11"]}`.
- The same jobs that take results take it: "Take in a result" for branches
  here, "Collect results from other copies" for copies. The program on
  `main` reads it as data and runs nothing from the branch.
- The sender is the branch's owner (for a copy) or the pusher (here), as
  GitHub reports them. The file name must carry that name. At most 50
  choices a file and five files a push; each file is taken once.
- These are a person's choices, under their name, exactly like the form's.
  Agents' choices do not come this way: they come from the compare-ideas
  tasks, where each pair is asked both ways and checked.
- The record stays public twice over: in `choices.jsonl` here and on the
  sender's own branch.

A volunteer's agent can make the copy itself (`gh repo fork` and push the
branch there), so nobody needs write access to the project. That only works
once the project's public home exists: a private repository cannot be copied
by outsiders.

### The branch route works too

After the merge, a branch `commons/2026-12-07-choices-test` holding
`choices/SkyeNygaard-2026-12-07.json` (one valid choice and one broken line)
was pushed here. "Take in a result" ran in under a minute, recorded the one
choice under the pusher's name with the file it came from, dropped the
broken line, and rebuilt the order of ideas. The test row was then removed.
The test branch is still there; deleting it was not allowed from the
session that ran the test. Collecting the same thing from someone's copy uses
the same code but is still untried on GitHub.

### Also changed

Nobody's choice counts on a match-up that holds their own idea. The page
does not know who you are, so this is enforced when the order is worked out.

### Not done, and why

- **Collecting from copies is still by hand**, and cannot be tried until the
  project is public somewhere.
- **The two jobs can collide.** The Ideas job and "Take in a result" both
  append to `choices.jsonl`; if they finish at the same moment, the second
  push fails and that batch must be re-sent. Rare at pilot volume. The fix,
  if it happens, is to give both jobs one concurrency group, or to keep one
  file per sender.

---

## 19. Studies and findings: one branch per piece of research (8 December)

Skye's model: each piece of research gets its own branch off the central
repository. When its results are final, it merges into main as a finding.
Several people, and several agents, can work on it at once, on the branch or
on branches of their own copies. This section is that model, made into one
system, and what is built.

### Three kinds of thing, kept apart

| | What it is | Where it lives | How it reaches main |
|---|---|---|---|
| **Result** | One sitting's raw output for one task | `commons/<date>` branch, then `results/` | Taken in automatically after the checks (unchanged, §9 and §17) |
| **Study** | One piece of research: reading results, analysing them, writing up what they show | `study/<id>` branch, folder `studies/<id>/` | When its leads comment `/ready` and a curator merges it |
| **Finding** | A study that has been merged | `studies/<id>/` on main, tag `finding/<id>/v<n>`, the Findings page | It is the merge |

Results stay automatic because a program can check them completely. A
finding is a claim about what results mean, which a program can only partly
check, so a person merges it.

### Branch names

```
main                  accepted: tasks, checked results, findings
commons/<date>        one sitting's raw results
study/<id>            one study's shared branch; becomes a finding
work/<id>/<name>      one person's or one agent's piece of a study
```

The same names are used in everyone's copy of the project, so a branch's
name says what it is wherever it is. Work branches use a different prefix
from study branches on purpose: git cannot hold both `study/x` and
`study/x/ada`, because one branch name cannot also be a folder of others.

### A study's folder

`studies/<id>/` holds only:

- `study.json`: title, question, `status` (draft, review, finding,
  retracted), `version`, `leads`, `people` (with what each did and which
  agent, if any), the `tasks`, `idea` and `plan` it draws on, and `open`:
  pieces of work anyone can pick up.
- `finding.md`: five sections, always the same: Answer, Evidence, How it
  was done, Limits, What would change this. The Answer is what the website
  shows first, so it is kept under 600 characters.
- `data/` (.csv .json .jsonl .md .txt) and `figures/` (.svg .png).

Code is allowed in `code/` since the morning of 8 December (below). The rule
from §17 still holds: nothing a contributor sends is ever run by a job that
can write.

### The life of a study

1. **Start.** Anyone fills in the "Start a study" form. The Studies job
   makes `study/<id>` from main with the folder in it, and the person who
   asked becomes its lead. Its pull request into main is the study's home:
   discussion, history and checks in one place. If GitHub will not let the
   job open that pull request (a repository setting, off by default), the
   job replies with a link for the lead to open it. At most three studies
   under way per lead, curators excepted.
2. **Work.** People and their agents work on `work/<id>/<name>` branches,
   here or in their own copies, and open pull requests into `study/<id>`.
   Agents follow `site/study.txt`. An open item is taken when a pull request
   names it ("o2: ..."); the Findings page shows which are taken. To build on
   someone else's unmerged work, branch from their work branch.
3. **Merge a piece.** A lead (or a curator) comments `/merge`. The job
   checks the pull request with the program on main: it touches only
   `studies/<id>/`, holds no links or code, keeps `status` at draft, cites
   only files that exist. Then it merges, as a merge commit so everyone's
   commits keep their names. Leads need no write access to the repository;
   the job does the merge.
4. **Ready.** A lead comments `/ready` on the study's pull request into
   main. The job sets `status` to review on the branch and checks the stricter
   rules: all five sections written, no TODO, no open items left. It sets a
   commit status, "finding check", and marks the pull request ready.
5. **Finding.** A curator reads it and merges it. On main, the Studies job
   stamps the study: status finding, date, the pull request, everyone to
   credit (leads, people listed, and the authors of every pull request that
   went into the study), and whether the plan was on main before the first
   result for its tasks. It tags `finding/<id>/v<n>` and rebuilds
   `site/data/findings.json`.
6. **Later.** A finding is never edited in place. A new version starts the
   study again (the same form, by a lead or curator): `study/<id>` is made
   again with version one higher, and goes through the same steps. To take a
   finding back, a new version adds `"retracted": "<why>"`; it is shown
   struck through, with the reason, and is never deleted.

`/check` works for anyone, on any study pull request, and reports what the
program on main thinks, without changing anything.

### Why it is shaped this way

I looked at how other open projects take a piece of work from a draft to an
accepted record.

- **Python's PEPs, Kubernetes' KEPs and Rust's RFCs** each keep a status in
  the document itself (draft, accepted or implementable, final or
  implemented; withdrawn, replaced), and the merge of a pull request is the
  moment of acceptance. KEPs point a replaced proposal at its replacement.
  Rust's process has a known gap: accepted RFCs can sit unmerged for months
  because nobody owns the merge step. Here the curator's merge is the only
  step, and the job does all the stamping.
- **Registered Reports** in journals review the plan before the data, then
  check the finished study against the plan. This project already writes
  plans before data (`plans/`). A finding records whether its plan came
  first, worked out from git history, not from anyone's say-so.
- **ReScience C and the Journal of Open Source Software** run review in
  GitHub pull requests and issues, with a bot that answers commands in
  comments. JOSS limits most commands to editors. `/merge` and `/ready`
  follow that: anyone can comment, only leads and curators are obeyed.
- **Manubot** writes papers in Markdown in a repository, checks each pull
  request automatically, and rebuilds the published version on every merge
  to main. The Findings page works the same way.
- **The Polymath projects** found that a shared effort needs an active lead
  and an easy way in for latecomers. A study has named leads, and its `open`
  list is the way in.
- **GitHub's own security guidance** ("pwn requests") says a job with write
  access must never run code from a pull request. Every Studies job checks
  out main, reads the pull request with `git archive` as plain files, and
  runs only main's program. Pull requests from copies still get the usual
  checks, which run with read access only.

### What is built (8 December)

- `tools/studies.py`: the checks, the stamping, the page data, and the
  GitHub side (start, /check, /merge, /ready). Its own tests run in Checks,
  with refused cases for links, code files, deep folders, large files,
  personal details, wrong status, a change outside the study, two studies at
  once, a quiet edit to a finding without a new version, and JSON built to
  crash a reader (`tests/test_studies.py`).
- `.github/workflows/studies.yml` and the "Start a study" issue form.
- `site/findings.html` (linked from every page) and `site/study.txt`.
- Checks now also run the study checks on every push, and on a pull request
  that touches a study, check that it touches only that study and is in the
  right state for where it is going. A study's pull request into main stays
  red until `/ready`, which is the point.

### What has run on GitHub

- **Start:** issue #20 made the branch `study/pilot-reworded-values` with its
  folder. Opening the pull request was refused (403), because the
  repository does not let jobs open pull requests. The job now falls back to
  asking the lead, and #21 was opened by hand as the study's home.
- **Work:** #22, from `work/pilot-reworded-values/SkyeNygaard` into the study
  branch, writes a practice finding from the one pilot result. Checks passed
  on it. Checks on #21 fail, as they should, until `/ready`.
- **Not yet run:** `/merge`, `/ready`, and publishing. Comments that start
  with a command cannot be posted from the cloud sessions that built this
  (a safety filter rewrites them), so the first one has to come from Skye.

### Not done, and why

- **The live site does not update itself yet.** `findings.json` changes on
  main, but the site goes live only with `npx wrangler deploy`. The job
  "Put the website live" (`deploy.yml`) does it on every change to `site/`,
  and after every job that commits to main, but only once the repository
  has a secret `CLOUDFLARE_API_TOKEN`: a token made on the Token Commons
  account from the "Edit Cloudflare Workers" template (add D1 edit if the
  first run asks for it). Until then it does nothing. Only Skye can make
  that token.
- **Branch protection.** When the repository is public, main should require
  the "finding check" status and a curator's approval for anything in
  `studies/`. GitHub offers that on public repositories, or on private ones with a paid plan.
- **Old study branches.** Turning on "Automatically delete head branches"
  in the repository settings removes `study/` and `work/` branches once
  merged; the tag keeps every finding's history.
- **A citable record.** Zenodo archives each GitHub release of a public
  repository and gives it a DOI, free. A release per finding would make each
  one citable. Worth doing once public; not possible before.

### Added 8 December, afternoon: the trail, plain write-ups, and notes from readers

Skye asked for three more things: every study keeps all the data it used and
a ledger; findings must make sense to a person; and there should be an easy
way for anyone to add to a study.

**The trail.** A study folder now also holds `ledger/` and `inputs/`.

- Each piece of work adds one ledger entry, `ledger/<date>-<name>.json`: who
  did it, which agent and tool, what it did, every project file it read with
  its SHA-256 fingerprint, every file it wrote, and usage readings if the tool
  shows them. `/merge` refuses a change without one, or one whose "wrote"
  leaves out a file the change touched. A fingerprint that does not match the
  file on main is refused, so "read" always points at the exact data.
- Files in `data/`, `figures/`, `ledger/` and `inputs/` can only be added.
  Editing or removing one is refused at `/merge` and on the way to main; a
  corrected table is a new file. Intermediate tables therefore stay in the
  finding, not just in git history.
- `/ready` copies every file the ledger says was read into `inputs/`, at the
  path it had (`inputs/results/<task>/<who>/replies.jsonl`), after checking
  its fingerprint. A finding carries its own data and does not depend on
  anything else in the repository staying put.
- Findings are merged into main with merge commits, never squashed, so each
  commit keeps its author.
- The Findings page shows the trail for each finding: ledger entries, input
  files, data files, and notes from readers.

**Plain write-ups.** The Answer is for someone who has never heard of the
project. `/ready` refuses an Answer over 600 characters, one with a sentence
over 35 words, or one with file names or code in it, and an Evidence section
that cites no file. A section left as the template wrote it counts as empty.
`site/study.txt` has the rest, for reviewers: answer first, say how sure in
words, a number a person can picture, who it matters to, no selling. These
follow the usual plain-language advice for research summaries (lead with the
finding, short sentences, define terms, state certainty in words).

**Notes from readers.** Every finding and every study under way on the
Findings page has "Add to this": a question, a problem, more evidence, or an
offer of help, with an optional name and no GitHub account. It goes to the
backend (`POST /api/notes`, 10 to 1,500 characters, the same per-address rate
limit as the rest, and at most 300 notes a day across everyone). Every three
hours the Studies job reads new notes (`GET /api/notes?after=N`) and posts
each one as a comment on the study's pull request, or on an issue labelled
`note` if it has none. Comments are quoted, with mentions and images
disarmed, and say they are unchecked. The page shows only how many notes a
study has, never their text: GitHub is where they are read, answered, and
removed if abusive, with the moderation tools it already has. People with a
GitHub account can comment on the study's pull request directly; the form
links to it.

### Added 8 December, morning: everything a paper would carry

Skye: a finding should hold the code that re-creates its results, and
anything else a standard paper includes. This reverses the earlier "no code
in a study" rule, without giving up the safety it bought: code is stored and
published, but no job that can write ever runs it.

| A paper has | A finding has |
|---|---|
| Abstract | Answer, checked for plain language |
| Introduction | Background (optional), with references |
| Methods | How it was done |
| Results | Evidence, citing files; tables in `data/`, figures in `figures/` |
| Code and data availability | `code/`, `data/`, `inputs/` (copies of every file read), all at a fixed tag |
| Reproducibility statement | Reproducing this (required): what to run, versions, how long |
| Discussion | Limits; What would change this |
| References | References (optional) |
| Author contributions | Who did what, built from the ledger at publishing |
| Citation | A citation line and `CITATION.cff`, written at publishing |
| Preregistration | Whether the plan was on main before the first result |

- **Code.** `code/` takes source files (Python, R, Julia, JavaScript, shell,
  SQL, notebooks, and config and lock files). `code/README.md` must name every
  file in `data/` and `figures/` and say how it is made, by a script or by
  hand from what; `/ready` checks this. Code is scanned for personal details
  like any other file, which catches hard-coded home folders.
- **Re-running.** If `code/run.sh` exists, the "Re-run a study" job runs it
  on a branch or finding tag and checks that every table it writes matches
  the study's copy byte for byte (figures are reported, not required to
  match). The job is started by hand, so only people with write access can
  start it. It has read access only and no secrets, uses separate copies for
  the study's code and the program that judges it, and stops after 25 minutes.
  This is the only place the project runs anything from a study.
- **The practice study** now has a script that re-creates its table exactly.

### Sources

- PEP 1 and its statuses: <https://peps.python.org/pep-0001/>
- Kubernetes enhancement proposals: <https://github.com/kubernetes/enhancements/tree/master/keps>
- Rust RFC merge procedure: <https://forge.rust-lang.org/lang/rfc-merge-procedure.html>; unmerged RFCs after FCP: <https://internals.rust-lang.org/t/how-can-we-solve-the-problem-of-unmerged-rfcs-after-their-fcp/24083>
- Registered Reports, two stages: <https://academic.oup.com/pnasnexus/pages/registered-reports-guidelines>
- ReScience C: <https://github.com/ReScience/ReScienceC>
- JOSS editorial bot: <https://joss.readthedocs.io/en/latest/editorial_bot.html>
- Manubot (PLoS Computational Biology, 2019): <https://doaj.org/article/7207318b36604170a02a4e5cb35809bc>
- Polymath, lessons: <https://www.nature.com/articles/461879a>; later count of projects: <https://ar5iv.labs.arxiv.org/html/2105.02303>
- GitHub Security Lab, "Preventing pwn requests": <https://securitylab.github.com/research/github-actions-preventing-pwn-requests>
- Pull requests from copies, maintainer edits: <https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/working-with-forks/allowing-changes-to-a-pull-request-branch-created-from-a-fork>
- Zenodo and GitHub releases: <https://docs.github.com/en/repositories/archiving-a-github-repository/referencing-and-citing-content>

## 20. Sending picks to the backend instead of GitHub (8 December)

Skye didn't want "Send my picks" to go through GitHub, so the Ideas page now
posts picks to the Worker on the free Token Commons account. No account is
needed to send.

**How it works.**

- The browser makes a random 32-digit key once and keeps it. It sends
  `{"key", "picks": ["s05 > s12", ...]}` to `POST /api/picks`, at most 200 a
  time.
- The Worker checks every pick against the ideas on the list, then stores one
  row per sending: a **code** (the first 16 hex digits of SHA-256 of the key),
  the time and the picks. The key itself is never stored. The code is safe to
  show: knowing it doesn't let anyone send under it.
- Four times a day the Ideas job reads `GET /api/picks?after=N` and copies each
  pick into `choices.jsonl` as `"who": "code:<code>"`, so the public record is
  the same as before.
- **Who counts (changed the same day, see "Sign in with GitHub" below).**
  Picks sent while signed in with GitHub carry the GitHub name. Picks sent
  without signing in carry only the code and never count on their own.

**Abuse and the free plan.**

- Anonymous junk can't move the order, because codes nobody signed in from don't count, and
  one judge's repeat picks of a pair count once (the latest).
- Sends are limited to 4 a minute per address (`PICKS_LIMIT`), before any
  database work, and each send is one database row whatever its size, so the
  free plan's 100,000 writes a day go a long way. Reading back is in fixed
  blocks of 200 ids, and full blocks are cached by Cloudflare for a day.
- If someone floods it anyway, the free plan stops with errors until midnight
  UTC. It can't bill. The Ideas job copies at most 25 blocks a run, so a flood
  can't make one run endless; junk rows could still be stripped from
  `choices.jsonl` by hand.
- The `picks` table is created by the Worker on first use, so a deploy needs no
  separate database step.

The GitHub form (`choices.yml`) and choices sent on a branch (§18) still work
for anyone who prefers them; the page just no longer uses the form.

**Voting for one idea (added 8 December).** Skye wanted people to be able to
push a particular idea up, not only through pairs. Each idea in the list has a
Vote button. A vote travels the same way as picks, written `+s05` (or `-s05`
to take it back), so the Worker, the code and the linking are unchanged. The
Ideas job copies votes into `votes-ideas.jsonl`; each sender's latest say per
idea stands. A vote from a linked, counted member backs the idea exactly as a
thumbs-up on its issue does, under the same cap. Clicks a second apart go as
one sending, so the rate limit isn't hit.

### Sign in with GitHub, and a light check on who counts (8 December)

Skye asked for "Sign in with GitHub" instead of linking codes by hand, and for
verification to be light: "some stake", not an elaborate process. Contributing
needs GitHub anyway. This replaces the LessWrong-bio membership form, its job,
the 14-day wait, and the "Count my picks" form.

**The rule.** A GitHub name counts once either is true:

1. the GitHub account is at least 180 days old, or
2. a result of theirs has been taken in (`results/index.json`).

Curators always count, and everyone already in `members.json` stays. The jobs
that see names (Ideas, Collect, Intake, the weekly vote count) check new names
against the rule and add whoever passes to `members.json`, with the reason, so
the list stays public. At most 50 account lookups a run. There is no waiting
period. The rule is the same for picks and votes on the site and for
thumbs-up, rockets and `/own` on GitHub.

**How sign-in works** (`backend/signin.js`). Free: a GitHub OAuth app plus the
Worker. No permissions are asked for; the access token is used once to read
the name and number and is then dropped. The sign-in is a cookie signed with a
key made from the app's secret, so it needs no database.

- GitHub allows one return address, and the site has more than one
  (`pages.dev`, two `workers.dev` names). GitHub always returns to
  `CALLBACK_ORIGIN` (`token-commons-api.token-commons.workers.dev`), which
  sends the person back to the site they started from with a two-minute
  ticket in the `#` part of the address. The page swaps the ticket for the
  cookie, and that only works in the browser that started, which holds a
  matching nonce cookie.
- Picks and votes sent while signed in carry the name (`login` column, added
  to the live table by the Worker on first use). The first time a browser
  sends while signed in, the Ideas job links its code to that name in
  `pickers.json`, so anything sent earlier from that browser counts too.
- Not signed in still works: picks are kept and shown in the public record but
  don't count.

**Setting it up (Skye, once).**

1. GitHub, Settings, Developer settings, OAuth Apps, New OAuth App. Name
   "Token Commons", homepage `https://token-commons.pages.dev`, callback
   `https://token-commons-api.token-commons.workers.dev/api/callback`.
2. Put the Client ID into `GITHUB_CLIENT_ID` in `wrangler.jsonc` (it is public).
3. Generate a client secret and run, in the repository folder,
   `npx wrangler secret put GITHUB_CLIENT_SECRET --name token-commons-api` and
   the same with `--name token-commons`, pasting the secret each time.

Steps 1 and 2 are done (app "Token Commons" on Skye's account, client ID
`Ov23liEYwuquxnp9tqGy`).

Until then the page says sign-in is coming and `/api/login` answers 503.
