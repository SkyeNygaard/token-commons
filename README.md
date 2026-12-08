# Token Commons

*Working name. Pilot stage: private, not open to volunteers.*

Volunteers let their own coding agent spend allowance that would otherwise
expire on a shared list of small research tasks. People suggest the questions,
members with a track record vote on plans, and every result is checked in a way
agreed before the work started. The first cause is AI safety.

Why, and how it is meant to work: [PLAN.md](PLAN.md) and [DESIGN.md](DESIGN.md).

## What is in here

| Folder or file | What it is |
|---|---|
| `site/` | The website: `index.html` (with the idea form and the sentences to copy), `ideas.html` (pick between two ideas, or see them in order), `findings.html` (findings, and studies under way), `sit.txt` (one sitting now, for any agent), `study.txt` (how an agent joins a study), `join.txt` (set up nightly sittings) and `run.txt` (the fixed instructions for a sitting). `ledger.css` styles every page, with the IBM Plex fonts served from `fonts/` |
| `ideas/` | Ideas proposed by an AI (`seeds.json`). People's ideas arrive as GitHub issues. `choices.jsonl` at the top holds every choice between two ideas, sent from the Ideas page to the backend (DESIGN.md §20), through the old GitHub form, or on a branch (§18). `pickers.json` links the Ideas page's codes to GitHub names. `votes-ideas.jsonl` holds votes for single ideas from the Ideas page |
| `.github/ISSUE_TEMPLATE/` | The forms on GitHub: suggest a question, suggest a task, propose a plan, become a voting member, start a study |
| `.github/workflows/` | The automatic jobs listed below |
| `tools/commons.py` | The program those jobs run: member checks, vote counting, building the task list, checking results |
| `tools/studies.py` | Studies and findings: checks a study, acts on `/check`, `/merge` and `/ready`, and turns merged studies into findings (DESIGN.md §19) |
| `studies/` | One folder per study: `study.json`, `finding.md`, its own `data/` and `figures/`, a `ledger/` of every piece of work, `inputs/` (copies of the data it read) and `code/` (what re-creates its tables). On main, each is a finding |
| `backend/` | The small tracking backend on Cloudflare: `worker.js` (started, done, what is running, picks from the Ideas page, and notes from readers on a study) and `schema.sql`. Goes live with `npx wrangler deploy` |
| `client/pace.py` | The rule for when donated work may run, with its tests and a simulated week. Used here to re-check every sitting's usage record. Nothing is installed on a volunteer's computer |
| `tasks/` | One folder per task: three practice tasks, the first batch of idea comparisons for agents (`compare-ideas-1`), and four "ask the model" tasks made from ideas s01, s02, s05 and s06, each question in five or six wordings |
| `plans/` | For each real task made from an idea, the prediction and the analysis, written before any result exists |
| `queue.json` | The task list sittings draw from. Built by a job, never edited by hand |
| `members.json`, `votes.json` | Who may vote, and who voted for what. Public by design |
| `causes/ai-safety/cause.json` | The cause's settings: who counts as a member, which kinds of task, what is excluded |
| `results/` | Checked results, one folder per task and volunteer. `index.json` lists each with how far it was checked; `summary.json` in a task's folder holds its score so far |
| `tests/` | Raw records of the tests reported in DESIGN.md: the rule-reading test, the cloud probe, the joining-page dry run and the first sitting |
| `research/`, `posts/` | Private working notes. They do not go public. `research/methods.md` holds the evidence on research methods, voting and checking, with the changes it argues for |

## Where it is online

<https://token-commons.pages.dev>, on Cloudflare Pages, on the free "Token
Commons" account. Pages serves `site/` and hands everything under `/api/` to
the backend Worker `token-commons-api` (`backend/worker.js`, `wrangler.jsonc`).
To update after changes: `npx wrangler deploy` in this folder for the backend,
then `npx wrangler pages deploy` in `pages/` for the site. It is not announced, carries the "not
open yet" notice, and tells search engines to stay away. `status.html` shows
the tasks, what has come back and the scores.

## How the pieces fit

1. **A question arrives.** Someone fills in the form on the website, which
   opens the "Suggest a research question" form on GitHub with their text in
   it. It gets the label `idea`.
2. **A member endorses it** (label `endorsed`), and someone writes a plan with
   the "Propose a plan" form (label `plan`).
3. **Members vote** by adding a thumbs-up to the plan. Once a week a job counts
   the thumbs-up from people who count (a GitHub account at least six months old,
   or a result taken in; DESIGN.md §20), and
   writes `votes.json`.
4. **Curators turn an approved plan into task folders** under `tasks/`. That
   merge is the gate: nothing reaches the list without it.
5. **The task list is rebuilt** from the open tasks, weighted by votes and by
   how many results each still wants.
6. **A volunteer's sitting** draws one task, does it, and pushes a result
   folder with a usage record on a branch named `commons/<date>`.
7. **The checks job** runs on that branch: the result must match its task, and
   the usage record must show the sitting kept the pacing rule.
8. **A study turns results into an answer.** Someone starts one with the
   "Start a study" form, which makes a branch `study/<id>`. People and their
   agents add to it through pull requests from `work/<id>/<name>` branches,
   which a lead merges by commenting `/merge`. When it is written up, a lead
   comments `/ready`, and a curator merges it into main, where it becomes a
   finding and appears on the Findings page. DESIGN.md §19 has the details.

## The automatic jobs

| Job | Runs when | Does |
|---|---|---|
| Checks | Every push and pull request | Runs both programs' own tests, then checks every result folder |
| Count votes and rebuild the task list | Mondays 06:00 UTC, or by hand | Counts members' thumbs-up, writes `votes.json` and `queue.json` |
| Take in a result | A sitting pushes a branch named `commons/<date>` | Checks the result with the program on `main` (never with anything from the branch), copies what passes into `results/`, lists it as machine-checked, rebuilds the task list and the scores. Also takes any choices between ideas in `choices/` on the branch |
| Collect results from other copies | By hand for now | The same, for branches in other people's copies of the project |
| Ideas | An idea or a batch of choices arrives, or the seeded ideas change | Gives each AI-proposed idea an issue, records choices, and works out the order shown on the website. A `/own` or `/drop` comment on an idea reruns it: an idea owned by a verified member moves up, within the same cap as thumbs-up and rockets |
| Tasks | A "Suggest a task" issue is opened, edited, labelled, closed or reopened | Checks the form and replies in one comment it keeps up to date. Once someone with write access adds the `live` label, writes `tasks/<name>/` from the issue and rebuilds the list; their later edits update it, and closing the issue or removing the label takes it off. An edit by anyone else removes `live`, so the listed task stays as approved. Wordings are fixed once a task has results. Anyone can comment `/own` (or tick the form's box) to own a task, and `/drop` to let go; a task owned by a verified member is handed out twice as often. Only "ask the model" tasks; others are still written by hand (`tools/issue_tasks.py`) |
| Studies | The "Start a study" form, a `/check`, `/merge` or `/ready` comment on a pull request, a study merged into main, and daily | Starts studies, checks and merges work into study branches, marks studies ready, then stamps merged ones as findings, tags them, and rebuilds `site/data/findings.json`. Always with the program on main |
| Re-run a study | By hand only | Runs a study's `code/run.sh` with read-only access and no secrets, and checks its tables come out exactly the same |
| Set up labels | The label list changes | Creates the labels the forms use |
| Publish the website | **By hand only** | Puts `site/` on the public web |

All of it stays inside what GitHub gives free.

**What has actually run on GitHub (7 December 2026):**

- Checks: passed, twice.
- Set up labels: failed once (it lacked permission to read a private
  repository), fixed, then passed. The six labels exist.
- Check a membership request: ran on a test request naming a LessWrong account
  that does not exist (issue #1). It replied "Not verified" and closed the
  request, as it should.
- Count votes and rebuild the task list: ran by hand with no plans to count,
  and saved an empty `votes.json` as the project's bot.
- Take in a result: ran on the first real sitting's branch
  (`commons/2026-12-07`). It filed the result under `results/` as
  machine-checked, wrote the first score and lowered that task's weight.
- Ideas, with choices: a test batch sent through the comparison page's form (issue #14). It recorded the three valid choices, dropped the two malformed lines, replied and closed the issue. The test rows were then removed so they do not count. On 8 December a second test (issue #23) checked the reply that says how many lines were left out; its row was removed too.
- Take in a result, with choices: a test branch carrying one choices file. It recorded the valid choice and rebuilt the ideas order; the test row was then removed.
- Collect results from other copies: never run on GitHub.
- Put the website live: runs on every change to `site/` or `backend/`, but deploys nothing until the `CLOUDFLARE_API_TOKEN` secret is added (it shows a warning saying so).

**Not yet exercised on GitHub:** a membership request that should pass, a vote
count with a real plan and member, a result that should be refused, and
collection from someone else's copy. The programs' own tests cover these with
made-up data only.

## Checking things yourself

```bash
python3 client/pace.py                 # the pacing rule: 19 checks and a simulated week
python3 tools/commons.py self-check    # member rules, vote counting, task list, result checks
python3 -m unittest discover -s tests -p 'test_*.py'   # hostile results, GitHub paging, the publish scan
python3 tools/studies.py self-check   # studies: the checks, merging, publishing a finding
python3 tools/studies.py check       # every study folder on this checkout
python3 tools/public_copy.py --check   # would anything private be published?
node --test tests/worker.test.mjs     # the tracking backend, against a real SQLite database (Node 22+)
python3 tools/commons.py build-queue   # rebuild queue.json after changing tasks/
python3 tools/commons.py make-comparison   # write the next batch of pairs for agents to compare
python3 -m http.server 8873 --directory site   # the website, at http://localhost:8873
```

## Not built yet

- Collecting results from other people's copies is written but has only run
  against a stand-in on this Mac. It cannot be tried for real until the project
  has a public home and someone has made a copy.
- Automatic membership checks for the EA Forum, GitHub history and vouching.
  Those requests are labelled for a curator.
- Tasks whose check means running submitted code (tests that must pass, numbers
  that must be reproduced). That needs GitHub's protections for outside
  contributions, which arrive with the point above.
- Scoring against answers that must stay hidden.

## Before this can open

These are decisions and switches for the project's owner. Nothing here has been
done.

The step-by-step version is in [PUBLISHING.md](PUBLISHING.md).

1. **Choose the public home.** Making this repository public would also publish
   its history, which contains private working notes. A fresh public
   repository holding only the public parts is cleaner. Its owner and name end
   up inside every volunteer's scheduled task, so they must be final before the
   first outside volunteer.
2. **Write to Anthropic and OpenAI** with the design (DESIGN.md §11), and
   publish what they say.
3. **Name the curators** in `causes/ai-safety/cause.json`.
4. **Protect the main branch** so that changes to `tasks/` need two approvals.
5. **Turn on GitHub Pages** (Settings, Pages, source "GitHub Actions"), then run
   the "Publish the website" job.
6. **Remove the "not open yet" notice** and the line in `site/index.html` that
   tells search engines to stay away.
7. **Licence: chosen.** MIT for the code (`LICENSE`), CC BY 4.0 for tasks and
   results (`LICENSE-DATA.md`), and a canary string in every task and result
   file so they can be kept out of training data.
