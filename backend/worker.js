// Token Commons backend: "what is running now" (display only, never trusted),
// and picks sent from the Ideas page.
//
//   POST /api/started  {"task", "handle", "family", "model"}  -> {"id"}
//   POST /api/done     {"id", "outcome"?: "sent" | "stopped"}  -> {"ok": true}
//   GET  /api/running                                         -> {"running": [...], "today": n}
//   GET  /api/runs                                            -> the run tracker: running now, the
//                                                                last week's runs, runs per day
//   POST /api/picks    {"key", "picks": ["s05 > s12", ...]}  -> {"saved": n, "code"}
//                      a pick can also be "+s05" (a vote for one idea) or "-s05" (vote taken back)
//   GET  /api/picks?after=N                                   -> {"sent": [...], "more": bool}
//
// Sending picks needs a GitHub sign-in (signin.js). They are stored under the
// GitHub name and a code from a key the browser keeps. The project's Ideas job
// copies them into the public choices.jsonl; only people who qualify count.
// Leases (leases.js): POST /api/lease, POST /api/lease/end, GET /api/leases hand out the
// next piece of work and list, in public, who holds what.
//   GET  /api/notes?after=N                                   -> {"notes": [...]}  old notes from
//                                                                readers, for the job that forwards them
//
// Everything else is the website's plain files, served without running this
// code. Built for Cloudflare's free plan: small requests, one or two database
// rows per call, a per-address rate limit before any database work.

import { signin, signedIn } from "./signin.js";
import { takeLease, endLease, listLeases, foldLeases } from "./leases.js";

const FAMILIES = { claude: "c", gpt: "g", gemini: "m", other: "o" };
const FAMILY_NAMES = { c: "claude", g: "gpt", m: "gemini", o: "other" };
const HANDLE = /^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$/;
// Model names as tools report them, e.g. "gpt-5.1-codex (high)" or "claude-opus-4-5 [1m]".
const MODEL = /^[A-Za-z0-9._:\/ ()\[\],+@-]{1,60}$/;
const ID = /^[0-9a-f]{16}$/;
const MAX_BODY = 512;
const KEY = /^[0-9a-f]{32}$/;
const PICK = /^\s*([a-z]\d{1,6})\s*>\s*([a-z]\d{1,6})\s*$/;
const VOTE = /^\s*([+-])\s*([a-z]\d{1,6})\s*$/;
const MAX_PICKS = 200;          // the page sends at most this many at once
const MAX_PICKS_BODY = 8192;
const PAGE = 200;             // picks rows per block when reading them back
const RUNNING_FOR = 6 * 60; // a sitting not marked done after 6 hours is no longer shown
const KEEP_DAYS = 7;

const minutes = (ms = Date.now()) => Math.floor(ms / 60000);

function json(body, status = 200, maxAge = 0) {
  return new Response(JSON.stringify(body), {
    status,
    headers: {
      "content-type": "application/json; charset=utf-8",
      "cache-control": maxAge ? `public, max-age=${maxAge}` : "no-store",
      "access-control-allow-origin": "*",
    },
  });
}

async function readBody(request, max = MAX_BODY) {
  const type = request.headers.get("content-type") || "";
  if (!type.startsWith("application/json")) return null;
  const length = Number(request.headers.get("content-length") || 0);
  if (length > max) return null;
  const text = await request.text();
  if (text.length > max) return null;
  try {
    const value = JSON.parse(text);
    return value && typeof value === "object" && !Array.isArray(value) ? value : null;
  } catch {
    return null;
  }
}

let taskCache = { at: 0, ids: new Set() };
async function taskIds(env, request) {
  if (Date.now() - taskCache.at < 5 * 60000) return taskCache.ids;
  const r = await env.ASSETS.fetch(new URL("/data/state.json", request.url));
  if (!r.ok) throw new Error("state.json: " + r.status);
  const state = await r.json();
  taskCache = { at: Date.now(), ids: new Set(state.tasks.map((t) => t.id)) };
  return taskCache.ids;
}

async function started(request, env) {
  const b = await readBody(request);
  if (!b) return json({ error: "send a small JSON body" }, 400);
  const family = FAMILIES[String(b.family || "").toLowerCase()];
  if (typeof b.task !== "string" || !(await taskIds(env, request)).has(b.task))
    return json({ error: "task is not on the list" }, 400);
  if (typeof b.handle !== "string" || !HANDLE.test(b.handle)) return json({ error: "bad handle" }, 400);
  if (!family) return json({ error: "family must be claude, gpt, gemini or other" }, 400);
  if (typeof b.model !== "string" || !MODEL.test(b.model)) return json({ error: "bad model" }, 400);
  const bytes = crypto.getRandomValues(new Uint8Array(8));
  const id = [...bytes].map((x) => x.toString(16).padStart(2, "0")).join("");
  await env.DB.prepare(
    "INSERT INTO sittings (id, task, handle, family, model, started) VALUES (?, ?, ?, ?, ?, ?)"
  ).bind(id, b.task, b.handle, family, b.model, minutes()).run();
  runningCache.at = 0;
  runsCache.at = 0;
  return json({ id });
}

// How a run ended, as the agent says: "sent" (a result was pushed) or
// "stopped" (it stopped before sending one). Older agents send no outcome.
const OUTCOMES = new Set(["sent", "stopped"]);

// The outcome column came after the table; adding it on first use means the
// live database needs no separate step after a deploy.
async function withOutcome(env, work) {
  try {
    return await work();
  } catch (e) {
    if (!/no such column: outcome|has no column named outcome/i.test(String(e && e.message))) throw e;
    try { await env.DB.prepare("ALTER TABLE sittings ADD COLUMN outcome TEXT").run(); }
    catch (again) { if (!/duplicate column/i.test(String(again && again.message))) throw again; }
    return await work();
  }
}

async function done(request, env) {
  const b = await readBody(request);
  if (!b || typeof b.id !== "string" || !ID.test(b.id)) return json({ error: "bad id" }, 400);
  if (b.outcome != null && !OUTCOMES.has(b.outcome)) return json({ error: "outcome must be sent or stopped" }, 400);
  await withOutcome(env, () =>
    env.DB.prepare("UPDATE sittings SET ended = ?, outcome = ? WHERE id = ? AND ended IS NULL")
      .bind(minutes(), b.outcome || null, b.id).run());
  runningCache.at = 0;
  runsCache.at = 0;
  return json({ ok: true });
}

// --- picks from the Ideas page ---------------------------------------------

let ideaCache = { at: 0, ids: new Set() };
async function ideaIds(env, request) {
  if (Date.now() - ideaCache.at < 5 * 60000) return ideaCache.ids;
  const r = await env.ASSETS.fetch(new URL("/ideas.json", request.url));
  if (!r.ok) throw new Error("ideas.json: " + r.status);
  const data = await r.json();
  ideaCache = { at: Date.now(), ids: new Set(data.ideas.map((i) => i.id)) };
  return ideaCache.ids;
}

// The code is the first 16 hex digits of the key's SHA-256. It is safe to show:
// knowing it does not let anyone send picks under it.
async function codeFor(key) {
  const hash = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(key));
  return [...new Uint8Array(hash)].slice(0, 8).map((x) => x.toString(16).padStart(2, "0")).join("");
}

// The picks table is new; making it here on first use means the live database
// needs no separate step after a deploy.
const PICKS_TABLE = `CREATE TABLE IF NOT EXISTS picks (
  id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT NOT NULL, at INTEGER NOT NULL, picks TEXT NOT NULL, login TEXT)`;
async function withPicksTable(env, work) {
  try {
    return await work();
  } catch (e) {
    const why = String(e && e.message);
    if (/no such table/i.test(why)) await env.DB.prepare(PICKS_TABLE).run();
    else if (/no such column: login|has no column named login/i.test(why))      // made before sign-in existed
      await env.DB.prepare("ALTER TABLE picks ADD COLUMN login TEXT").run();
    else throw e;
    return await work();
  }
}

async function sendPicks(request, env) {
  const b = await readBody(request, MAX_PICKS_BODY);
  if (!b) return json({ error: "send a small JSON body" }, 400);
  if (typeof b.key !== "string" || !KEY.test(b.key)) return json({ error: "bad key" }, 400);
  if (!Array.isArray(b.picks) || !b.picks.length || b.picks.length > MAX_PICKS)
    return json({ error: `picks must be a list of 1 to ${MAX_PICKS}` }, 400);
  const ids = await ideaIds(env, request);
  const kept = [];
  for (const p of b.picks) {
    const m = typeof p === "string" && p.match(PICK);
    if (m && m[1] !== m[2] && ids.has(m[1]) && ids.has(m[2])) kept.push(m[1] + " > " + m[2]);
    const v = !m && typeof p === "string" && p.match(VOTE);
    if (v && ids.has(v[2])) kept.push(v[1] + v[2]);
  }
  if (!kept.length) return json({ error: "no picks between ideas on the list" }, 400);
  const login = await signedIn(request, env);
  if (!login) return json({ error: "sign in with GitHub first" }, 401);
  const code = await codeFor(b.key);
  // One row per sending, however many picks it holds, so a day of the free
  // plan's database writes goes a long way.
  await withPicksTable(env, () =>
    env.DB.prepare("INSERT INTO picks (code, at, picks, login) VALUES (?, ?, ?, ?)")
      .bind(code, minutes(), kept.join("\n"), login).run());
  return json({ saved: kept.length, left_out: b.picks.length - kept.length, code, login });
}

// Read in fixed blocks of ids, so there are only so many different answers:
// a full block never changes and is kept in Cloudflare's cache for a day,
// which stops repeated reads from using up the free plan's database reads.
async function listPicks(request, env) {
  const after = Number(new URL(request.url).searchParams.get("after") || 0);
  if (!Number.isSafeInteger(after) || after < 0) return json({ error: "after must be a whole number" }, 400);
  const start = after - (after % PAGE);
  const cache = typeof caches !== "undefined" ? caches.default : null;
  const cacheKey = new Request(new URL("/api/picks?block=" + start, request.url));
  const hit = cache && (await cache.match(cacheKey));
  let body = hit ? await hit.json() : null;
  if (!body) {
    const { results } = await withPicksTable(env, () =>
      env.DB.prepare("SELECT id, code, at, picks, login FROM picks WHERE id > ? AND id <= ? ORDER BY id")
        .bind(start, start + PAGE).all());
    const last = await withPicksTable(env, () => env.DB.prepare("SELECT MAX(id) AS n FROM picks").first("n"));
    body = {
      sent: results.map((r) => ({
        id: r.id, code: r.code, login: r.login || null, at: new Date(r.at * 60000).toISOString().slice(0, 16) + "Z",
        picks: r.picks.split("\n"),
      })),
      more: (last || 0) > start + PAGE,
    };
    if (cache && body.more) await cache.put(cacheKey, json(body, 200, 86400));
  }
  return json({ sent: body.sent.filter((r) => r.id > after), more: body.more }, 200, body.more ? 3600 : 60);
}

// Kept for a few seconds in this copy of the program, so a busy status page
// costs one database read per copy, not one per visitor.
let runningCache = { at: 0, body: null };

async function running(env) {
  if (runningCache.body && Date.now() - runningCache.at < 10000) return json(runningCache.body, 200, 10);
  const now = minutes();
  const { results } = await env.DB.prepare(
    "SELECT task, handle, family, model, started FROM sittings WHERE ended IS NULL AND started > ? ORDER BY started DESC LIMIT 50"
  ).bind(now - RUNNING_FOR).all();
  const today = await env.DB.prepare("SELECT COUNT(*) AS n FROM sittings WHERE started >= ?")
    .bind(now - (now % 1440)).first("n");
  const body = {
    running: results.map((r) => ({
      task: r.task, handle: r.handle, family: FAMILY_NAMES[r.family], model: r.model,
      minutes: now - r.started,
    })),
    today,
  };
  runningCache = { at: Date.now(), body };
  return json(body, 200, 10);
}

// The run tracker (runs.html). Four small reads, kept for 30 seconds in each
// copy of the program. Runs older than a week only survive as daily counts
// (see fold), so the list covers a week and the chart covers 30 days.
let runsCache = { at: 0, body: null };
const CHART_DAYS = 30;
const day = (m) => new Date(m * 60000).toISOString().slice(0, 10);

async function runs(env) {
  if (runsCache.body && Date.now() - runsCache.at < 30000) return json(runsCache.body, 200, 30);
  const now = minutes();
  const from = now - (now % 1440) - (CHART_DAYS - 1) * 1440;
  const [recent, perDay, older, kept] = await withOutcome(env, () => env.DB.batch([
    env.DB.prepare(
      "SELECT task, handle, family, model, started, ended, outcome FROM sittings ORDER BY started DESC LIMIT 200"),
    env.DB.prepare(
      "SELECT date(started * 60, 'unixepoch') AS day, COUNT(*) AS n FROM sittings WHERE started >= ? GROUP BY 1"
    ).bind(from),
    env.DB.prepare("SELECT day, SUM(n) AS n FROM daily GROUP BY 1"),
    env.DB.prepare("SELECT COUNT(*) AS n FROM sittings"),
  ]));
  const counts = {};
  let total = (kept.results[0] || {}).n || 0;
  for (const r of older.results) {
    total += r.n;
    counts[r.day] = (counts[r.day] || 0) + r.n;
  }
  for (const r of perDay.results) counts[r.day] = (counts[r.day] || 0) + r.n;
  const days = [];
  for (let m = from; m <= now; m += 1440) days.push({ day: day(m), n: counts[day(m)] || 0 });
  const list = recent.results.map((r) => ({
    task: r.task, handle: r.handle, family: FAMILY_NAMES[r.family], model: r.model,
    started: new Date(r.started * 60000).toISOString().slice(0, 16) + "Z",
    minutes: (r.ended == null ? now : r.ended) - r.started,
    // running, sent, stopped, ended (no outcome given) or silent (never said done)
    state: r.ended != null ? r.outcome || "ended" : now - r.started < RUNNING_FOR ? "running" : "silent",
  }));
  const body = {
    at: new Date(now * 60000).toISOString().slice(0, 16) + "Z",
    running: list.filter((r) => r.state === "running").length,
    today: days[days.length - 1].n,
    week: days.slice(-7).reduce((a, d) => a + d.n, 0),
    total,
    runs: list,
    days,
  };
  runsCache = { at: Date.now(), body };
  return json(body, 200, 30);
}

// Notes: readers used to add these from the website without an account. That form
// is gone; this only lets the Studies job collect any that are left.
let notesTable = false;
async function ensureNotes(env) {
  if (notesTable) return;
  await env.DB.prepare(
    `CREATE TABLE IF NOT EXISTS notes (id INTEGER PRIMARY KEY AUTOINCREMENT, study TEXT NOT NULL,
     kind TEXT NOT NULL, text TEXT NOT NULL, name TEXT NOT NULL, at INTEGER NOT NULL)`
  ).run();
  notesTable = true;
}

async function listNotes(request, env) {
  const after = Number(new URL(request.url).searchParams.get("after") || 0);
  if (!Number.isInteger(after) || after < 0) return json({ error: "after must be a whole number" }, 400);
  await ensureNotes(env);
  const { results } = await env.DB.prepare(
    "SELECT id, study, kind, text, name, at FROM notes WHERE id > ? ORDER BY id LIMIT 100"
  ).bind(after).all();
  return json({ notes: results.map((n) => ({ ...n, at: new Date(n.at * 60000).toISOString() })) });
}

// Once a day: fold rows older than a week into daily counts, then delete them.
async function fold(env) {
  const cutoff = minutes() - KEEP_DAYS * 1440;
  await env.DB.batch([
    env.DB.prepare(
      `INSERT INTO daily (day, task, family, model, n)
       SELECT date(started * 60, 'unixepoch'), task, family, model, COUNT(*)
       FROM sittings WHERE started < ? GROUP BY 1, 2, 3, 4
       ON CONFLICT (day, task, family, model) DO UPDATE SET n = n + excluded.n`
    ).bind(cutoff),
    env.DB.prepare("DELETE FROM sittings WHERE started < ?").bind(cutoff),
  ]);
}

export default {
  async fetch(request, env) {
    const { pathname } = new URL(request.url);
    if (!pathname.startsWith("/api/")) return env.ASSETS.fetch(request);
    if (request.method === "OPTIONS")
      return new Response(null, {
        headers: {
          "access-control-allow-origin": "*",
          "access-control-allow-methods": "GET, POST",
          "access-control-allow-headers": "content-type",
        },
      });
    // Reading "what is running" is what every status page load does, so it
    // has its own, generous limit; the strict one is only for writes.
    const ip = request.headers.get("cf-connecting-ip") || "unknown";
    const limiter = request.method === "GET" ? env.READ_LIMIT
      : pathname === "/api/picks" ? env.PICKS_LIMIT : env.LIMIT;
    const { success } = await limiter.limit({ key: ip });
    if (!success) return json({ error: "too many requests, try later" }, 429);
    try {
      const viaGithub = await signin(request, env, pathname);
      if (viaGithub) return viaGithub;
      if (pathname === "/api/started" && request.method === "POST") return await started(request, env);
      if (pathname === "/api/done" && request.method === "POST") return await done(request, env);
      if (pathname === "/api/running" && request.method === "GET") return await running(env);
      if (pathname === "/api/runs" && request.method === "GET") return await runs(env);
      if (pathname === "/api/picks" && request.method === "POST") return await sendPicks(request, env);
      if (pathname === "/api/picks" && request.method === "GET") return await listPicks(request, env);
      if (pathname === "/api/notes" && request.method === "GET") return await listNotes(request, env);
      if (pathname.startsWith("/api/lease") && request.method === "POST") {
        runningCache.at = 0;        // a task lease starts or ends a run too
        runsCache.at = 0;
        if (pathname === "/api/lease") return await takeLease(request, env, json, readBody);
        if (pathname === "/api/lease/end") return await endLease(request, env, json, readBody, (id, outcome) =>
          withOutcome(env, () => env.DB.prepare("UPDATE sittings SET ended = ?, outcome = ? WHERE id = ? AND ended IS NULL")
            .bind(minutes(), outcome, id).run()));
      }
      if (pathname === "/api/leases" && request.method === "GET") return await listLeases(request, env, json);
      const allowed = { "/api/started": "POST", "/api/done": "POST", "/api/running": "GET", "/api/runs": "GET",
                        "/api/picks": "GET, POST", "/api/notes": "GET",
                        "/api/lease": "POST", "/api/lease/end": "POST", "/api/leases": "GET" }[pathname];
      if (allowed) {
        const r = json({ error: "use " + allowed }, 405);
        r.headers.set("allow", allowed);
        return r;
      }
      return json({ error: "not found" }, 404);
    } catch (e) {
      return json({ error: "backend unavailable" }, 503);
    }
  },
  async scheduled(event, env) {
    await fold(env);
    await foldLeases(env);
  },
};
