// Token Commons backend: "what is running now" (display only, never trusted),
// and picks sent from the Ideas page.
//
//   POST /api/started  {"task", "handle", "family", "model"}  -> {"id"}
//   POST /api/done     {"id"}                                 -> {"ok": true}
//   GET  /api/running                                         -> {"running": [...], "today": n}
//   POST /api/picks    {"key", "picks": ["s05 > s12", ...]}  -> {"saved": n, "code"}
//                      a pick can also be "+s05" (a vote for one idea) or "-s05" (vote taken back)
//   GET  /api/picks?after=N                                   -> {"sent": [...], "more": bool}
//
// Picks are stored under a code worked out from a key the browser keeps to
// itself, and under the sender's GitHub name if they signed in with GitHub
// (signin.js). The project's Ideas job copies them into the public
// choices.jsonl; only signed-in people who qualify count (docs/history/design-notes.md §20).
//   POST /api/notes    {"study", "kind", "text", "name"?}     -> {"id"}   a reader adds to a study
//   GET  /api/notes?after=N                                   -> {"notes": [...]}  for the job that
//                                                                forwards them to GitHub
//
// Everything else is the website's plain files, served without running this
// code. Built for Cloudflare's free plan: small requests, one or two database
// rows per call, a per-address rate limit before any database work.

import { signin, signedIn } from "./signin.js";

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
  return json({ id });
}

async function done(request, env) {
  const b = await readBody(request);
  if (!b || typeof b.id !== "string" || !ID.test(b.id)) return json({ error: "bad id" }, 400);
  await env.DB.prepare("UPDATE sittings SET ended = ? WHERE id = ? AND ended IS NULL")
    .bind(minutes(), b.id).run();
  runningCache.at = 0;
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
  const code = await codeFor(b.key);
  const login = await signedIn(request, env);      // null if not signed in with GitHub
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

// Notes: anyone can add a question, a problem, evidence or an offer of help to a
// study or finding from the website, with no GitHub account. Each one is public.
// The Studies job on GitHub reads them and posts them on the study's pull
// request, where its leads see them and a curator can remove abuse. The website
// shows only how many there are, never their text.
const KINDS = new Set(["question", "problem", "evidence", "help"]);
const STUDY = /^[a-z0-9][a-z0-9-]{2,47}$/;
const NOTE_BODY = 2048;
const NOTES_PER_DAY = 300;      // across everyone; past this, notes wait until tomorrow

let notesTable = false;
async function ensureNotes(env) {
  if (notesTable) return;
  await env.DB.prepare(
    `CREATE TABLE IF NOT EXISTS notes (id INTEGER PRIMARY KEY AUTOINCREMENT, study TEXT NOT NULL,
     kind TEXT NOT NULL, text TEXT NOT NULL, name TEXT NOT NULL, at INTEGER NOT NULL)`
  ).run();
  notesTable = true;
}

let studyCache = { at: 0, ids: new Set() };
async function studyIds(env, request) {
  if (Date.now() - studyCache.at < 5 * 60000) return studyCache.ids;
  const r = await env.ASSETS.fetch(new URL("/data/findings.json", request.url));
  if (!r.ok) throw new Error("findings.json: " + r.status);
  const d = await r.json();
  studyCache = { at: Date.now(), ids: new Set([...d.findings, ...d.in_progress].map((s) => s.id)) };
  return studyCache.ids;
}

// Control characters out, runs of blank lines squeezed, ends trimmed.
const clean = (t) => t.replace(/\r\n?/g, "\n").replace(/[\u0000-\u0008\u000b-\u001f\u007f\u200b-\u200f\u202a-\u202e]/g, "")
  .replace(/\n{3,}/g, "\n\n").trim();

async function addNote(request, env) {
  const type = request.headers.get("content-type") || "";
  const length = Number(request.headers.get("content-length") || 0);
  if (!type.startsWith("application/json") || length > NOTE_BODY) return json({ error: "send a small JSON body" }, 400);
  const raw = await request.text();
  let b;
  try { b = raw.length <= NOTE_BODY ? JSON.parse(raw) : null; } catch { b = null; }
  if (!b || typeof b !== "object" || Array.isArray(b)) return json({ error: "send a small JSON body" }, 400);
  if (typeof b.study !== "string" || !STUDY.test(b.study) || !(await studyIds(env, request)).has(b.study))
    return json({ error: "no such study" }, 400);
  if (!KINDS.has(b.kind)) return json({ error: "kind must be question, problem, evidence or help" }, 400);
  const text = typeof b.text === "string" ? clean(b.text) : "";
  if (text.length < 10 || text.length > 1500) return json({ error: "say it in 10 to 1500 characters" }, 400);
  const name = typeof b.name === "string" ? clean(b.name).replace(/\s+/g, " ").slice(0, 40) : "";
  await ensureNotes(env);
  const now = minutes();
  const today = await env.DB.prepare("SELECT COUNT(*) AS n FROM notes WHERE at >= ?").bind(now - (now % 1440)).first("n");
  if (today >= NOTES_PER_DAY) return json({ error: "too many notes today; try tomorrow" }, 429);
  const r = await env.DB.prepare("INSERT INTO notes (study, kind, text, name, at) VALUES (?, ?, ?, ?, ?) RETURNING id")
    .bind(b.study, b.kind, text, name, now).first("id");
  return json({ id: r });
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
      if (pathname === "/api/picks" && request.method === "POST") return await sendPicks(request, env);
      if (pathname === "/api/picks" && request.method === "GET") return await listPicks(request, env);
      if (pathname === "/api/notes" && request.method === "POST") return await addNote(request, env);
      if (pathname === "/api/notes" && request.method === "GET") return await listNotes(request, env);
      const allowed = { "/api/started": "POST", "/api/done": "POST", "/api/running": "GET",
                        "/api/picks": "GET, POST", "/api/notes": "GET, POST" }[pathname];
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
  },
};
