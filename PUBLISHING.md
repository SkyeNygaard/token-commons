# Publishing the code

How this private repository becomes a public one. The plan behind it is in
DESIGN.md §17. This file is the list of steps.

## What is already in place

- **A scan on every push.** `tools/public_copy.py --check` runs inside the
  Checks job (through `tests/test_public_copy.py`). It fails if anything that
  would be published holds an email address, a home folder path, or a key or
  token in a known format. So `main` stays ready to copy at any time.
- **The copy itself.** `python3 tools/public_copy.py OUT --repo OWNER/NAME`
  writes the public files into the empty folder `OUT`:
  - only files tracked by git, so nothing local or ignored gets in;
  - leaves out `research/`, `posts/` and `tests/cloud-probe/`;
  - turns links to those folders into plain text;
  - puts `OWNER/NAME` wherever this repository's address appears.
- **Checks that strangers' files cannot break.** `tests/test_hostile.py`
  sends malformed and hostile result folders and choice files through the
  checks. Each is refused; none crashes the intake job or reads outside the
  branch.

## Why a fresh repository and not this one

- This repository's history holds the private notes in `research/` and
  `posts/`, and early commits carry a personal email address as the author.
  Deleting files now does not remove them from history.
- A fresh repository starts with one commit made from the public copy, under
  GitHub's private "noreply" address.

## Steps

1. **Owner: Skye's own GitHub account** (decided 8 December), so the public
   repository will be `SkyeNygaard/<name>`. This private one needs renaming
   first if the public one is to be called `token-commons`.
2. **Licence: done** (8 December). `LICENSE` (MIT, code) and `LICENSE-DATA.md`
   (CC BY 4.0, tasks and results, with the canary string).
3. **Skye: create the empty public repository** (no README, no licence file,
   so the first push is clean).
4. **Claude: make and push the copy.**

   ```bash
   python3 tools/public_copy.py /tmp/public --repo OWNER/NAME
   cd /tmp/public && git init -b main && git add -A
   git -c user.name="Token Commons" -c user.email="<id>+<login>@users.noreply.github.com" \
       commit -m "Token Commons, first public version"
   git remote add origin https://github.com/OWNER/NAME.git && git push -u origin main
   ```

5. **Skye: switch on the protections** on the public repository:
   - Branch protection on `main`: pull requests only, Checks must pass, two
     approvals for changes under `tasks/`.
   - Settings, Actions: "Require approval for all outside collaborators" on
     workflows from forks.
   - Settings, Code security: secret scanning and push protection (free on
     public repositories).
6. **Point the website at it.** The copy already rewrites the GitHub links in
   `site/`. Deploy with `npx wrangler deploy`.
7. **Old site retired.** The Worker at `token-commons.skyenygaard.workers.dev`
   on the other Cloudflare account was deleted on 8 December.
8. **One outside sitting end to end**, from a second GitHub account, before
   anyone is invited.

## Open questions

- **Sleep hours: done** (8 December). Intake checks a result with the
  volunteer's time zone and waking hours, then files it without them and with
  `hours_checked`. The times of each reading stay, so a careful reader can
  still guess roughly when someone's sittings run.
- **`research/methods.md`.** Useful to the public, but its own header says its
  figures were read from search summaries and need checking before they are
  quoted anywhere public. Publish it once checked, or keep it private.
- **Leftover branches** (`claude/*`, `commons/2026-12-07-choices-test`) do not
  matter for the fresh repository. Skye can delete them here any time; the
  cloud sessions cannot.
