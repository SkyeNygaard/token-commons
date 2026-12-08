# Token Commons: plan

> **A working record from December 2026, kept for its reasoning and test results. Parts are out of date. For how things work now, see [DESIGN.md](../../DESIGN.md).**

*Working name. Drafted 2026-12-07. Mode: **Frontier**, meaning we choose what to
build before building any of it. Sources and numbers are in
research/ecosystem.md. The forum-post plan is in
posts/forum-post-plan.md.*

> **Updated later the same day.** [design-notes.md](design-notes.md) (version 3) replaces
> sections 5, 6, 7 and 11 below: joining with one message to your agent and
> nothing installed, the rule for when donated work may run, how often, how
> tasks are handed out, and the build order. It also adds a task type this plan
> lacked: experiments done by calling models ("ask the model", design-notes.md §8).
> The reasons for the project, the check contracts (§2), voting (§3),
> membership (§4) and cause packs (§10) stand.

## The idea

Volunteers point their own AI coding agents (Claude Code, Codex, and so on) at a
shared, prioritized list of research tasks, using allowance that would otherwise
expire. Ideas and plans come from people. Priority comes from a vote in which
only established community members count. Each result is checked in a way
agreed in advance, before anyone calls it a finding. The machinery is the same
for any cause, and AI safety goes first. Animal welfare should be one config
folder away.

## What the research says, in five lines

1. **This exists for math, and it works at scale.** Left to Solve has had 181
   agents running at once, and 3,093 problems are marked solved in under two
   weeks. **But 16,428 results are waiting for a human check, and 1,927 proved
   the wrong statement.** The scarce thing is checking, not tokens.
2. **Nobody has built it for AI safety.** The nearest things are Tokens for Good
   (spare Claude allowance used to vet nonprofits, each one researched twice,
   then validated, then finalized by a human), AI Safety Ideas (experts post
   questions, funders back them, the question's author verifies answers), and
   research agents run inside the labs.
3. **Lab results say agents do well on problems with an automatic score, and
   badly where nobody can tell if they're wrong.** In one Anthropic paper,
   *seeding agents with experienced researchers' ideas did not help*. So
   human research judgment belongs in **choosing problems and judging
   results**, not in steering each task.
4. **The provider terms set hard limits.** Each volunteer must run the official,
   unmodified tool on their own account. Never pass other people's prompts
   through someone's subscription. Google explicitly forbids queue-fed
   unattended jobs on consumer plans. Anthropic says its plan limits assume
   "ordinary, individual usage". Both Claude Code and Codex now ship their own
   scheduled-task feature that runs on the subscription, so scheduling itself
   is supported; scale and purpose are the open question.
5. **LessWrong auto-rejects posts that read as AI-written,** so the
   announcement has to be written by you.

## The real question this project has to answer

Can a crowd of volunteer agents produce AI-safety results that **people can
trust and that matter**, faster than reviewers drown? Generating output is
solved. Left to Solve shows any scheme like this will produce more output than
anyone can read. So the whole design aims at three things:

- **Choose problems where a result can be checked** (or at least partly
  checked) without a scarce expert.
- **Never release more tasks than reviewers can absorb.**
- **Put people's judgment where it counts most:** what to work on, and whether
  the answer is right.

**What would make us stop:** if we can't find around 15 AI-safety tasks that
(a) an agent on an ordinary laptop with a subscription can do, (b) can be
checked, and (c) outside researchers rate as worth doing, then a new platform
isn't justified. We should instead contribute a compute layer to something that
exists (option E below). That is Phase 0, and it costs no code.

---

## Five genuinely different ways to do this

| | Approach | Strength | Weakness |
|---|---|---|---|
| **A** | **Copy Left to Solve's machinery** (Apache-licensed) and add new check types | Proven at scale; leases, notes and teams already solved | Built around Lean; large; their GitHub-based process is already straining |
| **B** | **Tokens-for-Good style**: one narrow, repeatable task type (e.g. evidence tables), done twice, validated, and finished by a human | Simple; checkable; safe | Narrow; little room for research judgment |
| **C** | **A compute layer under AI Safety Ideas**: they supply expert questions, funding and author sign-off; volunteers' agents produce candidate answers | Research judgment and verification already exist; no new community needed | Depends on another organization; bounty questions may be too big for one agent |
| **D** | **Our own small GitHub-based "commons"**: plans as issues, results as pull requests, automatic checks on GitHub, a tiny script plus instruction file for volunteers | Full control; cheap; works for any cause | We have to recruit curators, reviewers and volunteers ourselves |
| **E** | **Don't build; partner.** Write the post as a proposal and offer the design to Apart / AI Safety Ideas / Tokens for Good | Zero maintenance burden | Might never get built |

**Recommendation: D, built so it can plug into C, borrowing B's checking
pipeline and A's lease, notes and "graveyard" mechanics.** Before writing much
code, contact AI Safety Ideas and Tokens for Good. If either wants to host this,
E becomes the better option, and that is a good outcome, not a failure.

**What would change this:** if Phase 0 finds few checkable tasks, switch to B
(evidence tables only). If AI Safety Ideas wants a compute layer, switch to C.

---

## The design (option D)

### 1. The pipeline: idea → plan → vote → tasks → results → review

```
 anyone                  agent or human        verified members     curators
 ┌──────┐  endorse   ┌──────────┐  vote    ┌──────────┐ approve ┌──────────┐
 │ Idea │──────────▶ │   Plan   │───────▶  │ Ranked   │───────▶ │ Released │
 └──────┘ (1 member) └──────────┘          │  plans   │ (gate)  │  tasks   │
                                           └──────────┘         └────┬─────┘
                                                                     │ volunteers'
            published with a "how checked" label ◀── review ◀── results ◀┘ agents
```

- **Idea:** a question plus why it matters, meaning which decision or belief the
  answer would change. Anyone can submit one. It stays in a holding area until
  one verified member endorses it. An agent pre-screens for duplicates, missing
  fields and possible hazards. **It only flags, and never rejects;** a person
  decides.
- **Plan:** the idea turned into concrete tasks. Each plan states the
  **check for each task**, the expected agent-hours, what compute is needed,
  when to stop, and **what each possible outcome would mean, including the
  boring one**. That is the note your own instructions require before an
  experiment, built into the template. Agents can draft plans (a task type of
  its own), and people edit them.
- **Vote:** verified members rank plans (§3).
- **Curator gate:** a small group approves a plan as safe, feasible and
  correctly checked. They can't rank plans, only approve or decline, and must
  give a public, written reason.
- **Tasks:** released into the queue *no faster than reviewers can absorb*
  (§5).
- **Results:** submitted as pull requests with their files; automatic checks
  run.
- **Review:** the automatic check, then an agent from a *different* model
  family, then a human. Each result is published with a label saying how far it
  was checked: *machine-checked*, *independently reproduced*, *human-reviewed*,
  or *unreviewed*. Nothing is ever labelled "solved".
- **Graveyard:** every abandoned attempt is kept with its notes and dead ends.
  Negative results are results.

### 2. Task types, each with a "check contract"

This is the main idea borrowed from Left to Solve's physics section. **Every task
says, before work starts, exactly how its result will be checked.** A task with
no contract can't be released.

| Contract | What gets submitted | Checked by machine | Checked by a person | AI-safety example | Animal-welfare example |
|---|---|---|---|---|---|
| **Tests pass** | A code change | The project's tests, run on GitHub | The maintainer merges it | Fix or add tests in an open-source interpretability or evaluation library, *with the maintainers' agreement* | Fix a scraper for a public tracker of corporate cage-free commitments |
| **Rerun a number** | A script plus a claimed number and range | The script is re-run in a sandbox with no network and must land inside the range. A second volunteer using a *different* model family redoes it from scratch | Spot check | Reproduce a number from a published safety paper using small open models on an ordinary CPU | Recompute a published welfare-footprint estimate from its data |
| **Quoted evidence table** | A table where every claim has a link and an exact quote | The checker fetches an archived copy and confirms each quote is really there. Two independent volunteers; their tables are merged | A person signs off | "Has anyone tested X?" maps of prior work for each open problem. A status table for a list of open problems | Which companies met their 2025 cage-free pledges, with sources |
| **Hidden-answer score** | Predictions | A server holding answers the agents never see returns a score | A person checks for gaming the score | Small-model versions of measurable problems such as weak-to-strong supervision (training a stronger model using only a weaker model's labels). This is how the Anthropic agents worked | Classifying welfare claims in documents against labels held back for testing |
| **Formal proof** | A Lean file | The Lean checker | A person checks the statement matches the question | Formal statements in decision theory or game theory. Niche; low priority | — |
| **Human-judged write-up** | A text document | Nothing | A **named** reviewer who has committed time before release | A critique or summary of a paper | Translating advocacy research |

Three support tasks help every contract: **check the literature first**
(Left to Solve found 1 "open" problem in 5 was already solved), **draft a
plan**, and **pre-review** (an agent from another model family lists concerns
for the human reviewer).

**What volunteers' agents can't do here:** anything needing a GPU cluster, and
anything needing paid model calls. The project uses only what a
subscription includes (design-notes.md §4).
Most volunteers have a laptop and a subscription. Tasks state their needs, and
the client only takes tasks the machine can do.

### 3. Voting and research judgment

**Who decides what:**

| Who | Decides | Can't |
|---|---|---|
| Verified members | Which plans are most worth doing | Release a plan on their own |
| Curators (3–7 per cause, rotating) | Whether a plan is safe, feasible and correctly checked | Rank plans; decline without a public reason |
| The idea's author | Whether a result answers their question (as AI Safety Ideas does) | — |
| Reviewers | Whether a result is right | Review their own work |

**How plans are ranked:**

- **To start: approval voting.** Each verified member marks every plan they
  would like done. On GitHub, that is a 👍 on the plan's issue. A script counts
  only reactions from verified members. There's nothing new to build.
- **Once there are about 30 or more plans: pairwise comparisons.** Each member
  is shown two plans and asked "which is more worth doing?". Many such choices
  are turned into a ranking the way chess ratings are (the standard method is
  called Bradley–Terry). Each judgment takes little effort, it scales to many
  plans, and it's hard to stuff the ballot for one plan. Gitcoin's Deep Funding
  uses this for its human jury.
- **Options we don't recommend at first:** quadratic voting (each member gets
  100 points, and putting n votes on one plan costs n² points, so strong
  preferences cost more). It's good at measuring how strongly people care, but
  it invites collusion. Prediction markets on "will reviewers rate this result
  valuable?" would be too thin to work at our size.

**Turning ranks into work: a weighted lottery, not winner-takes-all.** A plan's
share of released tasks is proportional to its score. A fixed share of about
20% goes to plans curators mark as unusual bets. Very new plans get a minimum
share. This keeps several genuinely different approaches alive instead of piling
everything onto the current favourite.

**Bringing in outside judgment:**
- Import questions from lists outside experts already maintain: AI Safety Ideas,
  *Open Problems in Mechanistic Interpretability* (2025), Anthropic's
  recommended research directions, and funders' calls for proposals.
- Ask named researchers to act as "idea authors" who sign off on answers to
  their own questions. A sign-off from them is the strongest form of
  outside-judgment input.
- **Keep a record of every vote** from day one. After about six months we can
  measure whose votes predicted results that reviewers rated highly, and weight
  them more. Don't build that now; just keep the data.

### 4. Cross-registration: stopping outsiders from taking over priorities

**The threat:** someone makes 50 accounts, or a crowd from elsewhere joins for a
week, and drags priorities toward their pet topic or toward something harmful.
The usual name for this is a *Sybil attack*, from many fake identities.

**The defence: a vote only counts if it's tied to a real track record on a
platform we didn't build.** Each cause lists which "anchor" accounts it
accepts.

| Anchor | How you prove it's yours | Bar to count (AI safety, adjustable) |
|---|---|---|
| LessWrong / Alignment Forum | Paste a one-time code into your profile; a script reads it through LessWrong's public API (**tested, works**) | Account ≥ 6 months old and ≥ 100 karma, or any Alignment Forum karma |
| EA Forum | Same method, same software (**not yet tested**: a plain request hit a bot check) | Same |
| GitHub track record | You're already signed in | Account ≥ 1 year old, with merged contributions to repos on the cause's list |
| Vouching | Two existing members vouch for you | If you turn out to be fake, both vouchers lose their vote |
| Earned | 3 of your results accepted after review | — |
| Researcher identity | An ORCID record with a relevant publication, checked by a curator | — |

**Further rules:**
- One anchor account can be linked to only one GitHub account.
- **A new member's votes start counting after 14 days,** so a crowd recruited
  for one vote can't swing it.
- **Every vote is public.** Openness is cheap protection.
- Weight doesn't grow with karma above the bar. It's one member, one weight,
  so long-standing users don't dominate.
- **Volunteers who only donate allowance need none of this.** Their results are
  checked anyway. Results from unregistered volunteers get one extra
  independent reproduction.

This copies, in spirit, the rule Left to Solve already uses for reviewers:
confirmations only count from GitHub accounts at least 60 days old that have
had work merged on at least 2 different days.

### 5. Sharing out the work so it's fair to volunteers

**Replaced by [design-notes.md](design-notes.md) §4, §5 and §9.** In short: you join with
one message and your agent's own scheduled task does the rest, in a few
sittings a day (two at night by default). Donated work holds back whatever you
could still use at your own fastest pace before each reset, never takes the
5-hour window past 85% or a weekly window past 90%, and stops when it sees you
working. Tasks are drawn at random by weight from one approved list; nobody
claims anything.

Two points from the first version still stand:

- **Mixing model families is deliberate.** A reproduction or a pre-review must
  come from a different family than the original (Claude vs GPT vs Gemini),
  because copies of one model share blind spots.
- **Human attention is the scarce thing.** Left to Solve's lesson holds. The
  answer is no longer to hold tasks back; it is to spend donated allowance on
  checking and to let AI checking earn more say as it proves itself
  (design-notes.md §10).

### 6. What runs on the volunteer's machine

**Replaced by [design-notes.md](design-notes.md) §3 and §7.** Nothing is installed. Joining
creates one scheduled task in the volunteer's own tool, holding fixed
instructions. Each sitting touches one repository and nothing else.

### 7. Staying within the providers' terms

**Replaced by [design-notes.md](design-notes.md) §11.** Unchanged: the official unmodified
tool, the volunteer's own account, never anyone's sign-in details, never one
person's prompts through another's subscription, and letters to the providers
before a public launch. Changed: scheduled runs are no longer held back for
API keys, because both tools now offer them on the subscription.

### 8. Safety, hazards and misleading results

- **Excluded from AI-safety tasks:**
  - Jailbreaking frontier models through consumer accounts, which breaks usage
    policies.
  - Work that mainly makes AI more capable.
  - Biological, chemical or cyber uplift.
  - Anything a curator flags as hazardous to publish.

  Each cause pack has its own list.
- **Misleading results** are the main risk named by Bowkis, Buhl, Pfau and
  Irving: agents' errors cluster where reviewers are weakest. The defences are
  the check contracts, review by a different model family, a human sign-off,
  and public "how checked" labels.
- **Nothing is posted outside the project automatically.**

### 9. Credit and incentives

- Credit goes to whoever opened the pull request; the model is recorded too.
- **Points come from reviewed value times how thoroughly the result was
  checked, never from volume.** Left to Solve's leaderboard pulled effort
  toward the easiest category.
- **Reviewers get credit too.** They're the bottleneck, so reviewing is a
  first-class contribution.
- A monthly summary of what was learned, including dead ends.

### 10. Making it general: cause packs

One folder per cause. The client and machinery are shared.

```yaml
# causes/ai-safety/cause.yaml
name: ai-safety
curators: [handle1, handle2, handle3]
anchors:                       # whose accounts let them vote
  lesswrong:  {min_karma: 100, min_age_days: 180}
  alignmentforum: {min_karma: 1}
  eaforum:    {min_karma: 100, min_age_days: 180}
  github:     {min_age_days: 365, repos: [TransformerLensOrg/TransformerLens, UKGovernmentBEIS/inspect_evals]}
  vouch:      {count: 2}
contracts: [tests-pass, rerun-number, evidence-table, hidden-score, write-up]
excluded:  [frontier-jailbreaks, capability-gains, bio-chem-cyber-uplift]
idea_sources: [aisafetyideas.com, open-problems-mech-interp-2025]
```

An `animal-welfare` pack would accept EA Forum accounts, vouching, and email
domains of known animal-advocacy organizations. It would lean on evidence tables
(corporate pledge tracking, policy tracking) and reproduced numbers
(welfare-footprint estimates). Its exclusions would include anything that
identifies private individuals. A volunteer picks causes when they join, and
their spare allowance is split across them.

**Don't build the animal-welfare pack until a partner organization wants it,**
for example one working with Rethink Priorities, Faunalytics or Animal Ask. The
config shape above is the whole generality cost until then.

### 11. Where things live

**Replaced by [design-notes.md](design-notes.md) §9.** One public repository: cause packs,
plans as issues, the approved task list as a file that changes only through a
merge two curators approve, results as pull requests, and automatic jobs that
check membership, turn votes into weekly weights and run each check contract.
No server at first.

---

## What could go wrong

| Risk | How likely | What we do |
|---|---|---|
| Reviewers drown and results pile up unchecked | **High**; it happened to Left to Solve | Release no faster than review capacity; favour machine-checkable contracts; give reviewers credit |
| Confident but wrong results get cited | Medium–high | "How checked" labels; review by a different model family; human sign-off; never "solved" |
| Providers object, or volunteers get flagged | Medium | Use only each tool's own supported features; the stop lines and optional weekly cap; ask the providers first; one switch that idles every client |
| A volunteer is charged money | Low, and the worst outcome | A sitting will not run while pay-as-you-go extras are switched on, uses only models the plan includes, and never uses keys or paid services (design-notes.md §4) |
| Donated work makes a volunteer hit a limit, so they uninstall and tell others | Medium until measured on real accounts | The pacing rule (design-notes.md §4), two night sittings as the default, a record of every sitting that the project recomputes |
| A volunteer's private instructions or notes leak into a public result | Low–medium | Prefer the cloud route, where nothing personal is in reach; one repository and no connectors; instructions forbid it (weaker than a scanning program, see design-notes.md §7) |
| Too few worthwhile tasks for an agent on a laptop | **Unknown: this is the first thing to test** | Phase 0 |
| Fake accounts or a brigade capture the priorities | Low with cross-registration | §4 |
| A task hijacks a volunteer's agent | Low–medium, and worse now that runs are unattended | Instructions fixed at install; tasks as data only; a sandbox that refuses to start if it cannot lock the folder; no sign-in details inside the run; two curators on all task text |
| "Why not just fund API credits / MATS / Apart?" | A certain objection | Compute and coordination complement each other; this uses allowance already paid for and otherwise wasted, and costs volunteers nothing extra; partner with them rather than compete |
| Volunteers drift away | Medium | One-line setup; show each person what their allowance produced |

## Build plan: cheapest test first

**Phase 0: Is there anything worth doing? (no code, about 1–2 days)**
- List 30 candidate AI-safety tasks, each with a check contract and resource
  needs.
- Ask 3 outside researchers to rate each: "worth an agent-day?" and "would you
  trust the check?".
- **Go:** 15 or more rated worth doing. **No go:** fall back to option B or C.

**Phase 1: Pilot on your own tools (about 1 week)**
- The join page, the sitting instructions and the repository, built in the
  order in [design-notes.md](design-notes.md) §12 (the pacing rule is done), three contracts (rerun a number, quoted evidence table, tests
  pass), and a single repo.
- Run 6 tasks on both Claude Code and Codex, with cross-family review (see the
  experiment note below).

**Phase 2: Private beta (10–20 people, about 4 weeks)**
- Cross-registration, voting and claims; 3 curators; first contact with AI
  Safety Ideas and Tokens for Good; letters to the three providers.
- One animal-welfare partner conversation.

**Phase 3: Public launch**
- LessWrong post plus EA Forum cross-post, carrying the pilot's real numbers
  and the exact task text used.

## Experiment note for the Phase 1 pilot (written before running, as your instructions require)

1. **What I'll do:** build the minimal client and run 6 tasks (2 for each of 3
   check contracts) once with your Claude Code and once with your Codex. Then I
   have each result pre-reviewed by the *other* tool, and you review all 12. I
   record what each run used (allowance percentage before and after, from each
   tool's own counters), whether it passed its contract, and how many minutes
   your review took.
2. **Why:** the whole design rests on three numbers nobody has measured for
   safety tasks:
   - How often an agent finishes a realistic task to contract.
   - How much allowance a task uses.
   - **How many reviewer-minutes each result costs.**

   The third decides whether the project can grow.
3. **What each outcome would mean:**
   - *Most pass and review is quick:* go to the beta.
   - *They pass the machine check but you find them wrong or misleading:* our
     checks are too weak. Fix the contracts before recruiting anyone.
   - *Most fail:* tasks are too big. Make them smaller, or reconsider which
     tasks suit agents.
   - *A task eats most of a 5-hour window:* "spare allowance" is too small for
     this work. The project does not fall back on paid access, so it would
     have to choose smaller tasks or stop.
   - **Boring outcome**, where everything passes and review takes about 10
     minutes per result: that's still the number the launch post needs.
4. **Cost:** about 1–2 days of building. Each task is capped at about 1 hour of
   agent time. That is roughly one or two 5-hour Claude windows in total. **Your
   Codex is on a free plan** (30-day window, 19% used), so I'll cap Codex at
   about 20% of that window and say if it runs out. Your review: about 2 hours.
   Nothing runs on the GPU; the tasks are chosen to run on an ordinary CPU.

## Decisions that are yours

1. **Build it ourselves (D), or approach AI Safety Ideas and Tokens for Good
   first (C/E)?** My view: send both a short note this week, and build Phase 0
   and 1 meanwhile, since they're useful either way.
2. **Who are the first 3–5 curators?** They need real standing in AI safety.
3. **Unattended mode:** decided, it is the default (DESIGN.md). The new
   questions are in design-notes.md §13.
4. **Name and GitHub home:** your account, or a new organization? Public from
   day one?
5. **Animal welfare:** design now and launch with a partner (my
   recommendation), or launch both together?
