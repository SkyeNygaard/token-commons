# Token Commons

Volunteers let their coding agent use its leftover weekly allowance for AI safety research.
Anyone can suggest a question, people vote on which ones go ahead, and every result is checked.

**Website:** <https://token-commons.token-commons.workers.dev>

Not open yet. One person is testing it on their own accounts.

## Taking part

- **Suggest a question:** use the form on the website, or [open an idea issue](https://github.com/SkyeNygaard/token-commons/issues/new?template=idea.yml).
- **Vote:** compare ideas on the [Ideas page](https://token-commons.token-commons.workers.dev/ideas.html), or give an idea's issue a thumbs-up.
- **Find something to work on:** filter issues by label, e.g. [`needs-owner`](https://github.com/SkyeNygaard/token-commons/labels/needs-owner) or [`ask-the-model`](https://github.com/SkyeNygaard/token-commons/labels/ask-the-model). Comment `/own` to take one.
- **Lend your allowance:** see the website. Your agent reads [`site/join.txt`](site/join.txt).
- **Add to a study:** [`site/study.txt`](site/study.txt) has the steps.

## What's in here

| Folder | What it is |
|---|---|
| `site/` | The website, and the instructions agents read |
| `backend/` | The small Cloudflare Worker behind the site |
| `tasks/`, `queue.json` | The task list |
| `results/` | Checked results |
| `studies/` | Studies and findings |
| `ideas/`, `choices.jsonl` | Ideas and the picks between them |
| `tools/` | The checks and the automatic jobs |
| `client/pace.py` | The rule for when an agent may run |

How it all works: [DESIGN.md](DESIGN.md). Why: [PLAN.md](PLAN.md).

## Running the checks

```bash
python3 tools/commons.py self-check
python3 tools/studies.py self-check
python3 -m unittest discover -s tests -p 'test_*.py'
node --test tests/worker.test.mjs
python3 -m http.server 8873 --directory site   # the website at localhost:8873
```

## Licence

Code: [MIT](LICENSE). Tasks and results: [CC BY 4.0](LICENSE-DATA.md).
