// Leases: the project hands each run one piece of work and holds it for that run,
// in public, so many agents can share a task or a study without doing the same
// piece twice. Nothing here is secret and nothing here is trusted: a lease only
// decides what to hand out next. Results are still checked on their own.
//
//   POST /api/lease      {"handle", "family", "model", "allows": [...], "skip": [task ids]}
//                        -> {"lease", "run", "task", "piece", "path", "until", ...} or {"none": why}
//   POST /api/lease      {"handle", "family", "model", "study": id, "item": "o2" (optional)}
//                        -> the same, for one open item of a study
//   POST /api/lease      {"renew": lease id}                 -> {"lease", "until"}
//   POST /api/lease/end  {"id": lease id, "outcome": "sent" | "dropped"}  -> {"ok": true}
//   GET  /api/leases                                         -> {"held": [...], "recent": [...]}
//   GET  /api/leases?closed_after=ISO                        -> {"closed": [...], "more": bool}
//                        every lease that ended or ran out after that time, for the job that
//                        copies them into leases.jsonl in the repository
//
// The pieces come from /data/queue.json, which the project's jobs write from tasks/
// and results/. A task with no "pieces" in its task.json is one piece, "all".

const ID = /^[0-9a-f]{16}$/;
const HANDLE = /^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$/;
const MODEL = /^[A-Za-z0-9._:\/ ()\[\],+@-]{1,60}$/;
const WORD = /^[a-z0-9][a-z0-9-]{0,63}$/;
const FAMILIES = { claude: "c", gpt: "g", gemini: "m", other: "o" };
const FAMILY_NAMES = { c: "claude", g: "gpt", m: "gemini", o: "other" };
const ALLOWS = ["replies only", "scratch folder", "network", "several runs"];
const ONE_RUN = 4 * 60;          // a run lasts at most three hours (run.txt), plus slack
const MANY_RUNS = 30 * 60;       // a piece that takes several nights must be picked up again by the next night
const STUDY_ITEM = 3 * 24 * 60;  // study work is done by hand, over days
const LONGEST = 14 * 24 * 60;    // renewing never holds a piece longer than two weeks in all
const SENT_HOLDS = 48 * 60;      // a sent result is taken in within a day; until then its piece stays held
const MOST_HELD = 3;             // live leases one GitHub name can hold at once

const minutes = (ms = Date.now()) => Math.floor(ms / 60000);
const iso = (m) => (m == null ? null : new Date(m * 60000).toISOString().slice(0, 16) + "Z");

const TABLE = `CREATE TABLE IF NOT EXISTS leases (
  id TEXT PRIMARY KEY, work TEXT NOT NULL, piece TEXT NOT NULL, handle TEXT NOT NULL,
  family TEXT NOT NULL, model TEXT NOT NULL, taken INTEGER NOT NULL, until INTEGER NOT NULL,
  hold INTEGER NOT NULL, ended INTEGER, outcome TEXT, run TEXT)`;

// The table is new; making it on first use means the live database needs no separate step.
async function withTable(env, work) {
  try {
    return await work();
  } catch (e) {
    if (!/no such table/i.test(String(e && e.message))) throw e;
    await env.DB.prepare(TABLE).run();
    return await work();
  }
}

function randomId() {
  const bytes = crypto.getRandomValues(new Uint8Array(8));
  return [...bytes].map((x) => x.toString(16).padStart(2, "0")).join("");
}

let files = {};
async function siteFile(env, request, path) {
  const hit = files[path];
  if (hit && Date.now() - hit.at < 5 * 60000) return hit.body;
  const r = await env.ASSETS.fetch(new URL(path, request.url));
  if (!r.ok) throw new Error(path + ": " + r.status);
  const body = await r.json();
  files[path] = { at: Date.now(), body };
  return body;
}

// What a lease looks like to everyone: no lease ids (they let a holder renew or end it).
function shown(row, now) {
  const status = row.outcome || (row.until > now ? "held" : "ran out");
  const study = row.work.startsWith("study:");
  return {
    task: study ? null : row.work, study: study ? row.work.slice(6) : null,
    piece: row.piece === "all" ? null : row.piece, handle: row.handle,
    family: FAMILY_NAMES[row.family] || "other", model: row.model,
    taken: iso(row.taken), until: iso(row.until), ended: iso(row.ended), status,
  };
}

let listCache = { at: 0, body: null };
export async function listLeases(request, env, json) {
  const now = minutes();
  const after = new URL(request.url).searchParams.get("closed_after");
  if (after != null) {
    const t = Date.parse(after);
    if (!Number.isFinite(t)) return json({ error: "closed_after must be a time like 2026-12-08T00:00Z" }, 400);
    const { results } = await withTable(env, () => env.DB.prepare(
      `SELECT * FROM leases WHERE (ended IS NOT NULL OR until <= ?) AND COALESCE(ended, until) > ?
       ORDER BY COALESCE(ended, until), id LIMIT 201`).bind(now, minutes(t)).all());
    return json({ closed: results.slice(0, 200).map((r) => ({ ...shown(r, now), closed: iso(r.ended ?? r.until) })),
                  more: results.length > 200 }, 200, 60);
  }
  if (listCache.body && Date.now() - listCache.at < 10000) return json(listCache.body, 200, 10);
  const { results } = await withTable(env, () => env.DB.prepare(
    "SELECT * FROM leases WHERE taken > ? ORDER BY taken DESC LIMIT 300").bind(now - LONGEST).all());
  const held = results.filter((r) => !r.ended && r.until > now).map((r) => shown(r, now));
  const recent = results.filter((r) => r.ended || r.until <= now).slice(0, 100).map((r) => shown(r, now));
  listCache = { at: Date.now(), body: { held, recent } };
  return json(listCache.body, 200, 10);
}

// Leases that still keep a piece from being handed out again: live ones, and results
// sent in the last two days that the project has not taken in yet.
function holding(rows, now, doneBy) {
  return rows.filter((r) => (!r.ended && r.until > now)
    || (r.outcome === "sent" && r.ended > now - SENT_HOLDS
        && !(doneBy(r) || []).includes(`${r.handle.toLowerCase()}/${FAMILY_NAMES[r.family]}`)));
}

function pickWeighted(options) {
  const total = options.reduce((s, o) => s + o.weight, 0);
  let x = (crypto.getRandomValues(new Uint32Array(1))[0] / 2 ** 32) * total;
  for (const o of options) if ((x -= o.weight) < 0) return o;
  return options[options.length - 1];
}

async function renew(b, env, json) {
  if (typeof b.renew !== "string" || !ID.test(b.renew)) return json({ error: "bad lease id" }, 400);
  const now = minutes();
  const row = await withTable(env, () => env.DB.prepare("SELECT * FROM leases WHERE id = ?").bind(b.renew).first());
  if (!row || row.ended) return json({ error: "no such lease, or it has ended" }, 404);
  if (row.until <= now) return json({ error: "this lease ran out; ask for a new piece" }, 409);
  const until = Math.min(now + row.hold, row.taken + LONGEST);
  await env.DB.prepare("UPDATE leases SET until = ? WHERE id = ?").bind(until, row.id).run();
  listCache.at = 0;
  return json({ lease: row.id, until: iso(until) });
}

export async function takeLease(request, env, json, readBody) {
  const b = await readBody(request, 2048);
  if (!b) return json({ error: "send a small JSON body" }, 400);
  if (b.renew != null) return renew(b, env, json);
  const family = FAMILIES[String(b.family || "").toLowerCase()];
  if (typeof b.handle !== "string" || !HANDLE.test(b.handle)) return json({ error: "bad handle" }, 400);
  if (!family) return json({ error: "family must be claude, gpt, gemini or other" }, 400);
  if (typeof b.model !== "string" || !MODEL.test(b.model)) return json({ error: "bad model" }, 400);
  const me = `${b.handle.toLowerCase()}/${FAMILY_NAMES[family]}`;
  const now = minutes();
  const { results: live } = await withTable(env, () => env.DB.prepare(
    "SELECT * FROM leases WHERE taken > ? AND (ended IS NULL OR (outcome = 'sent' AND ended > ?))")
    .bind(now - LONGEST, now - SENT_HOLDS).all());
  const mine = live.filter((r) => !r.ended && r.until > now && r.handle.toLowerCase() === b.handle.toLowerCase());

  let offer;
  if (b.study != null) {
    if (typeof b.study !== "string" || !WORD.test(b.study)) return json({ error: "bad study id" }, 400);
    const study = ((await siteFile(env, request, "/data/findings.json")).in_progress || []).find((s) => s.id === b.study);
    if (!study) return json({ error: "no study under way with that id" }, 400);
    const items = (study.open || []).map((o) => o.id).filter((id) => typeof id === "string" && WORD.test(id));
    const held = new Set(holding(live.filter((r) => r.work === "study:" + b.study), now, () => []).map((r) => r.piece));
    if (b.item != null) {
      if (!items.includes(b.item)) return json({ error: "that study has no open item with that id" }, 400);
      if (held.has(b.item)) {
        const r = live.find((x) => x.work === "study:" + b.study && x.piece === b.item && !x.ended);
        return json({ error: "someone holds that item", held: r ? shown(r, now) : null }, 409);
      }
      offer = { work: "study:" + b.study, piece: b.item, hold: STUDY_ITEM, path: `studies/${b.study}/` };
    } else {
      const free = items.find((id) => !held.has(id));
      if (!free) return json({ none: "every open item of this study is held or there are none" });
      offer = { work: "study:" + b.study, piece: free, hold: STUDY_ITEM, path: `studies/${b.study}/` };
    }
  } else {
    // A piece that takes several runs is picked up again by the same contributor's next run.
    const going = mine.find((r) => !r.work.startsWith("study:") && r.hold === MANY_RUNS && r.family === family);
    if (going) {
      const until = Math.min(now + going.hold, going.taken + LONGEST);
      const run = randomId();
      await env.DB.batch([
        env.DB.prepare("UPDATE leases SET until = ?, run = ? WHERE id = ?").bind(until, run, going.id),
        env.DB.prepare("INSERT INTO sittings (id, task, handle, family, model, started) VALUES (?, ?, ?, ?, ?, ?)")
          .bind(run, going.work, b.handle, family, b.model, now),
      ]);
      listCache.at = 0;
      return json({ lease: going.id, run, task: going.work, piece: going.piece === "all" ? null : going.piece,
                    path: `tasks/${going.work}/`, until: iso(until), resumed: true });
    }
    const allows = new Set(["replies only", ...(Array.isArray(b.allows) ? b.allows : [])
      .filter((a) => ALLOWS.includes(a))]);
    const skip = new Set(Array.isArray(b.skip) ? b.skip.filter((s) => typeof s === "string") : []);
    const queue = await siteFile(env, request, "/data/queue.json");
    const options = [];
    for (const t of queue.tasks || []) {
      if (!t.weight || skip.has(t.id) || !(t.requires || []).every((r) => allows.has(r))) continue;
      const pieces = t.pieces || [];
      const several = (t.sittings || 1) > 1 || (t.requires || []).includes("several runs");
      for (const p of pieces) {
        if (!p.left || (p.done_by || []).includes(me)) continue;
        const rows = live.filter((r) => r.work === t.id && r.piece === p.id);
        if (rows.some((r) => !r.ended && r.handle.toLowerCase() === b.handle.toLowerCase())) continue;
        const held = holding(rows, now, () => p.done_by).length;
        options.push({ work: t.id, piece: p.id, hold: several ? MANY_RUNS : ONE_RUN, path: t.path || `tasks/${t.id}/`,
                       free: Math.max(0, p.left - held), weight: t.weight / pieces.length, holders: rows });
      }
    }
    if (!options.length) return json({ none: "nothing on the list that this contributor and model can still do" });
    const free = options.filter((o) => o.free > 0).map((o) => ({ ...o, weight: o.weight * o.free }));
    if (free.length) offer = pickWeighted(free);
    else {
      // Everything is held. Hand out a held piece anyway, so a run is never blocked by
      // someone holding work they will not finish; the answer says it is doubled.
      offer = pickWeighted(options);
      offer.doubled = holding(offer.holders, now, () => []).map((r) => shown(r, now));
    }
  }
  if (mine.length >= MOST_HELD)
    return json({ error: `${b.handle} already holds ${mine.length} pieces; end or finish one first`,
                  held: mine.map((r) => shown(r, now)) }, 409);

  const id = randomId(), run = randomId();
  const until = now + offer.hold;
  const study = offer.work.startsWith("study:");
  const writes = [env.DB.prepare(
    "INSERT INTO leases (id, work, piece, handle, family, model, taken, until, hold, run) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)")
    .bind(id, offer.work, offer.piece, b.handle, family, b.model, now, until, offer.hold, study ? null : run)];
  // A task lease also shows on the website as a run in progress (the same row /api/started makes).
  if (!study) writes.push(env.DB.prepare(
    "INSERT INTO sittings (id, task, handle, family, model, started) VALUES (?, ?, ?, ?, ?, ?)")
    .bind(run, offer.work, b.handle, family, b.model, now));
  await withTable(env, () => env.DB.batch(writes));
  listCache.at = 0;
  const out = { lease: id, until: iso(until), path: offer.path, piece: offer.piece === "all" ? null : offer.piece };
  if (study) Object.assign(out, { study: offer.work.slice(6), item: offer.piece });
  else Object.assign(out, { run, task: offer.work });
  if (offer.doubled) out.doubled = offer.doubled;
  return json(out);
}

// endRun(run id, "sent" | "stopped") marks the run shown on the website as over.
export async function endLease(request, env, json, readBody, endRun) {
  const b = await readBody(request);
  if (!b || typeof b.id !== "string" || !ID.test(b.id)) return json({ error: "bad lease id" }, 400);
  if (!["sent", "dropped"].includes(b.outcome)) return json({ error: 'outcome must be "sent" or "dropped"' }, 400);
  const now = minutes();
  const row = await withTable(env, () => env.DB.prepare("SELECT run FROM leases WHERE id = ? AND ended IS NULL").bind(b.id).first());
  if (!row) return json({ ok: true });      // already ended, or never was: nothing to do
  await env.DB.prepare("UPDATE leases SET ended = ?, outcome = ? WHERE id = ? AND ended IS NULL")
    .bind(now, b.outcome, b.id).run();
  if (row.run) await endRun(row.run, b.outcome === "sent" ? "sent" : "stopped");
  listCache.at = 0;
  return json({ ok: true });
}

// Once a day: leases closed more than 30 days ago are already copied into the repository.
export async function foldLeases(env) {
  await withTable(env, () => env.DB.prepare(
    "DELETE FROM leases WHERE COALESCE(ended, until) < ?").bind(minutes() - 30 * 1440).run());
}

export function resetLeaseCaches() {
  files = {};
  listCache = { at: 0, body: null };
}
