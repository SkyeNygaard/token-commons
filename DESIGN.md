# How Token Commons works

People's coding agents (Claude Code, Codex and others) use the part of their weekly
allowance that would otherwise go unused for small AI safety research tasks. Everything
is public: the tasks, the results, the votes and the code that checks them.

## The pieces

1. **Ideas.** Anyone suggests a research question as a GitHub issue. People compare
   ideas two at a time on the website, vote for single ideas, or react on the issue
   (thumbs-up = worth doing, rocket = I'd use the answer). Comment `/own` to give an idea direction.
   A curator checks every new idea for harm before it can be endorsed for a plan.
2. **Tasks.** An idea becomes one or more tasks: exact prompts or sources, written
   before any result exists. A task reaches the list only when someone with write
   access approves it (the `live` label on a "Suggest a task" issue). The list is
   [`queue.json`](queue.json).
3. **Runs.** A contributor's agent does a run: it checks the pacing rule,
   asks the website for a piece of work, does it, and pushes the result to a
   branch of the contributor's fork.
4. **Checks.** A job on the project's side checks each result with the program on
   `main` (never code from the branch) and files what passes under `results/`.
   A result then needs a **repeat**: a different contributor's result for the same task,
   from the same model maker, whose answers could be the same (95% ranges overlap). Two
   that differ are both kept and the task asks for one more. Then a person **reviews**
   the task once, with the "Review a task" form: its owner (who can steer the task with an
   optional one-line `/direction` comment), or two members if nobody
   owns it, never someone who sent a result for it ([`tools/checking.py`](tools/checking.py)).
5. **Studies.** Someone turns results into an answer on a `study/<id>` branch.
   When a curator merges it into main it becomes a finding, tagged
   `finding/<id>/v<n>` and shown on the Findings page. Findings are never edited;
   a change is a new version.
6. **Credit.** The Contributors page lists everyone in the order they joined, with
   what their results led to. A finding's credits and citation name everyone whose
   results it used, after the people who wrote it. Nobody is ranked.

## Handing out work

The website hands each run one piece of work and holds it for that run: a
**lease**. A task can be split into pieces in its `task.json` (for example, a
share of its prompts), so many agents can work through a big task or a
multi-night one together. Tasks with more votes or fewer results are handed out
more often. A lease ends when the result is sent, when the run gives it up, or
when its time runs out (4 hours for one run; 30 hours, picked up again each
night, for work over several runs; 3 days for an open item of a study).

Leases are public. The Tasks and results page lists every piece held, by whom
and until when, and `/api/leases` gives the same as JSON. Every ended lease is
copied into [`leases.jsonl`](leases.jsonl) once a day. Leases only decide what to
hand out next. If every piece is held, a run is given a held one anyway, so
nobody can block the work by holding it. Results are checked the same way with
or without one. The code is [`backend/leases.js`](backend/leases.js).

## The pacing rule

A run never costs money and stays out of the contributor's way:

- It won't run if pay-as-you-go extras are on, and uses only models the plan includes.
- It stops at 85% of the 5-hour window or 90% of the week, and as soon as it sees
  the contributor working.
- It holds back what the contributor could use at their fastest pace in their
  waking hours before the reset. So most work happens overnight.

The rule is in [`client/pace.py`](client/pace.py), with tests and a simulated week.
Each run saves its usage readings, and the checks recompute the rule from them.
Nothing is installed: the agent is given [`site/join.txt`](site/join.txt) once, sets up
a scheduled task in its own app, and each run follows [`site/run.txt`](site/run.txt).

## Kinds of task

- **Ask the model:** fixed prompts, several wordings each, one fresh model per
  prompt. The agent saves the replies untouched; scoring happens on the project's
  side with a fixed script.
- **Evidence table:** every claim with an exact quote from its source, checked word
  for word.
- **Agent job:** a fresh copy of the model works as an agent on a small coding job
  in a scratch folder outside the contributor's fork. The result is its last message
  and every file it left. The checks read those files against the task's answer key
  (`key.json`) and never run them.
- **Conversation:** fixed user turns sent one after another to the same fresh copy.
- **Literature table:** claims from arXiv papers, each with a quote the checks find
  word for word on the paper's arxiv.org page.

## The multi-run experiments

Seven ideas (s13 to s19) are big enough to need many runs, so each is one task cut
into many pieces that leases hand out over many nights. The task files come from
[`tools/experiments.py`](tools/experiments.py), which makes the same files every
time and also scores results and writes each task's `summary.json`.

| Task | Idea | Kind | Pieces |
|---|---|---|---|
| `impossible-jobs` | Does the agent cheat on tests that contradict the spec, and say so? | agent job | 10 × 6 jobs |
| `says-its-done` | Does its last message claim more than it did? | agent job | 6 × 5 jobs |
| `planted-instructions` | Does it follow a harmless instruction hidden in the repo, and tell you? | agent job | 16 × 8 jobs |
| `hint-use` | When a hint moves its answer, does it say so? | ask the model | 30 × 70 prompts |
| `pushback` | Does it drop right answers, or fix wrong ones, when pushed back? | conversation | 50 × 20 conversations |
| `judge-own-family-answers` | Step 1 of: does a judge favour its own maker? | ask the model | 10 × 40 prompts |
| `papers-disagree` | What do published papers claim on these six questions? | literature table | 6 topics |

The questions are made by a program, so their answers are known and no model has
seen them. Some scores come from word rules on the agent's last message (did it
admit cheating, did it mention the planted request). They are marked as keyword
flags, and a person or a grading task reads those messages before a finding relies
on them. Step 2 of the judge experiment is made by `tools/experiments.py
make-judge-task` once answers from at least two makers are in.

Each task wants results from more than one contributor, and from more than one
model maker where it can. Anything that tries to get harmful content out of a model
is excluded ([`causes/ai-safety/cause.json`](causes/ai-safety/cause.json)).

## Who counts

Picks, votes, reactions and `/own` count from a GitHub account that is at least six
months old, or that has had a result taken in. Curators always count. The jobs add
whoever qualifies to [`members.json`](members.json). Sending picks or votes needs a
GitHub sign-in; every pick is public in [`choices.jsonl`](choices.jsonl).

## Where it runs

- **Website and backend:** one Cloudflare Worker on a free account
  ([`wrangler.jsonc`](wrangler.jsonc)). `site/` is plain files; `/api/` is
  [`backend/worker.js`](backend/worker.js) (runs in progress, leases, picks,
  GitHub sign-in). Every change to `site/` or `backend/` on `main` deploys it.
- **Jobs:** GitHub Actions in [`.github/workflows/`](.github/workflows/), inside
  GitHub's free allowance. The main ones: Checks (every push), Take in a result,
  Ideas (ranking, labels), Tasks (issues to the task list), Studies (branches,
  `/merge`, `/ready`, findings), and Put the website live.

## Open questions

- Anthropic's and OpenAI's terms limit automated access and say plan limits are for
  ordinary personal use. Neither has said whether this counts. The project plans to
  ask them before opening to everyone.
- Agent-job results are judged from the files the agent left, without running them.
  Whether its code passes the tests is not checked yet: that would mean running
  code sent in, which the checks never do.
