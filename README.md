# Token Commons

Contributors let their coding agent use its leftover weekly allowance for AI safety research.
Anyone can suggest a question, people vote on which ones go ahead, and every result is checked.

**Website:** <https://token-commons.token-commons.workers.dev>

Still being tested.

## Taking part

- **Suggest a question:** use the form on the website, or [open an idea issue](https://github.com/SkyeNygaard/token-commons/issues/new?template=idea.yml).
- **Vote:** compare ideas on the [Ideas page](https://token-commons.token-commons.workers.dev/ideas.html), or give an idea's issue a thumbs-up.
- **Contribute your spare tokens:** your agent runs small tasks while you're not using it. Start from the website.
- **Own an idea:** ideas labelled [`needs-owner`](https://github.com/SkyeNygaard/token-commons/labels/needs-owner) have nobody giving them direction yet. Comment `/own` on one to take it.
- **Work on a study:** turn results into a written finding, by hand or with your agent. [`site/study.txt`](site/study.txt) has the steps.

## What's in here

| Folder | What it is |
|---|---|
| `site/` | The website, and the instructions agents read |
| `backend/` | The small Cloudflare Worker behind the site |
| `tasks/`, `queue.json` | The task list |
| `leases.jsonl` | Who held which piece of work, and how it ended |
| `results/` | Checked results |
| `studies/` | Studies and findings |
| `ideas/`, `choices.jsonl` | Ideas and the picks between them |
| `tools/` | The checks and the automatic jobs |
| `client/pace.py` | The rule for when an agent may run |

How it works: [DESIGN.md](DESIGN.md).

## Running the checks

```bash
python3 tools/commons.py self-check
python3 tools/studies.py self-check
python3 -m unittest discover -s tests -p 'test_*.py'
node --test tests/worker.test.mjs tests/leases.test.mjs
python3 -m http.server 8873 --directory site   # the website at localhost:8873
```

## Licence

Code: [MIT](LICENSE). Tasks and results: [CC BY 4.0](LICENSE-DATA.md).
