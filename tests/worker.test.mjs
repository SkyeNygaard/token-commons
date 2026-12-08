// Tests for backend/worker.js, run with `node --test tests/` (Node 22 or later).
// The database is a real SQLite one in memory, built from backend/schema.sql, behind a
// small stand-in for Cloudflare's D1 interface, so the SQL itself is exercised.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { DatabaseSync } from "node:sqlite";

const worker = (await import("../backend/worker.js")).default;
const SCHEMA = readFileSync(new URL("../backend/schema.sql", import.meta.url), "utf8");
const STATE = { tasks: [{ id: "option-order" }, { id: "test-or-real" }] };
const IDEAS = { ideas: [{ id: "s01" }, { id: "s02" }, { id: "i30" }] };
const FINDINGS = { findings: [{ id: "pilot-reworded-values" }], in_progress: [{ id: "option-order-study" }] };

function d1() {
  const db = new DatabaseSync(":memory:");
  db.exec(SCHEMA);
  const statement = (sql, args = []) => ({
    bind: (...a) => statement(sql, a),
    run: async () => { db.prepare(sql).run(...args); return { success: true }; },
    all: async () => ({ results: db.prepare(sql).all(...args) }),
    first: async (col) => { const row = db.prepare(sql).get(...args); return row ? (col ? row[col] : row) : null; },
  });
  return { db, prepare: (sql) => statement(sql), batch: async (list) => { const out = []; for (const s of list) out.push(await s.all()); return out; } };
}

function env({ allow = true, state = STATE, ideas = IDEAS, schema = true } = {}) {
  const limiter = { limit: async () => ({ success: allow }) };
  const file = (u) => String(u).endsWith("/ideas.json") ? ideas
    : String(u).endsWith("/data/findings.json") && state ? FINDINGS : state;
  const e = {
    DB: d1(), LIMIT: limiter, READ_LIMIT: limiter, PICKS_LIMIT: limiter,
    ASSETS: { fetch: async (u) => file(u) ? new Response(JSON.stringify(file(u))) : new Response("gone", { status: 404 }) },
  };
  if (!schema) e.DB.db.exec("DROP TABLE picks");
  return e;
}

let n = 0;   // each request from its own address, and the program's caches are per copy
const call = (e, method, path, body, headers = {}) => worker.fetch(new Request("https://x.test" + path, {
  method, body: body == null ? undefined : typeof body === "string" ? body : JSON.stringify(body),
  headers: { "content-type": "application/json", "cf-connecting-ip": "10.0.0." + (n++ % 250), ...headers },
}), e);
const good = { task: "option-order", handle: "SkyeNygaard", family: "claude", model: "claude-opus-4-5 [1m]" };

test("started, running, done", async () => {
  const e = env();
  const r = await call(e, "POST", "/api/started", good);
  assert.equal(r.status, 200);
  const { id } = await r.json();
  assert.match(id, /^[0-9a-f]{16}$/);
  let run = await (await call(e, "GET", "/api/running")).json();
  assert.equal(run.running.length, 1);
  assert.equal(run.running[0].family, "claude");
  assert.equal(run.running[0].model, "claude-opus-4-5 [1m]");
  assert.equal(run.today, 1);
  assert.equal((await call(e, "POST", "/api/done", { id })).status, 200);
  run = await (await call(e, "GET", "/api/running")).json();
  assert.equal(run.running.length, 0);
  assert.equal(run.today, 1);
});

test("model names as tools report them are taken", async () => {
  for (const model of ["gpt-5.1-codex (high)", "gemini-3-pro", "sonnet 4.5", "o4-mini@2026-01-01", "a/b:c,d+e"]) {
    const r = await call(env(), "POST", "/api/started", { ...good, model });
    assert.equal(r.status, 200, model);
  }
});

test("bad input is refused with a reason, never stored", async () => {
  const e = env();
  const cases = [
    [{ ...good, task: "not-a-task" }, /task/],
    [{ ...good, task: 5 }, /task/],
    [{ ...good, handle: "-bad" }, /handle/],
    [{ ...good, handle: "a".repeat(40) }, /handle/],
    [{ ...good, family: "llama" }, /family/],
    [{ ...good, model: "" }, /model/],
    [{ ...good, model: "x".repeat(61) }, /model/],
    [{ ...good, model: "<script>" }, /model/],
    [{ ...good, model: "a\nb" }, /model/],
    [[1, 2], /JSON/],
    ["not json", /JSON/],
    [{ ...good, pad: "x".repeat(600) }, /JSON/],
  ];
  for (const [body, why] of cases) {
    const r = await call(e, "POST", "/api/started", body);
    assert.equal(r.status, 400, JSON.stringify(body).slice(0, 40));
    assert.match((await r.json()).error, why);
  }
  const plain = await call(e, "POST", "/api/started", JSON.stringify(good), { "content-type": "text/plain" });
  assert.equal(plain.status, 400);
  assert.equal(e.DB.db.prepare("SELECT COUNT(*) AS n FROM sittings").get().n, 0);
  for (const id of ["", "zz", "0123456789abcdef0", 7]) {
    assert.equal((await call(e, "POST", "/api/done", { id })).status, 400);
  }
});

test("wrong method, unknown path, rate limit", async () => {
  const e = env();
  const r = await call(e, "GET", "/api/started");
  assert.equal(r.status, 405);
  assert.equal(r.headers.get("allow"), "POST");
  assert.equal((await call(e, "POST", "/api/running", {})).status, 405);
  assert.equal((await call(e, "GET", "/api/nothing")).status, 404);
  assert.equal((await call(env({ allow: false }), "POST", "/api/started", good)).status, 429);
  const pre = await call(e, "OPTIONS", "/api/started");
  assert.equal(pre.headers.get("access-control-allow-origin"), "*");
});

test("a missing task list is a 503, not a crash", async () => {
  // The task list is cached for five minutes per copy, so this copy has to be fresh.
  const fresh = (await import("../backend/worker.js?fresh=" + Date.now())).default;
  const r = await fresh.fetch(new Request("https://x.test/api/started", {
    method: "POST", body: JSON.stringify(good), headers: { "content-type": "application/json" },
  }), env({ state: null }));
  assert.equal(r.status, 503);
});

test("the daily fold keeps counts and deletes old rows", async () => {
  const e = env();
  const now = Math.floor(Date.now() / 60000);
  const add = e.DB.db.prepare("INSERT INTO sittings (id, task, handle, family, model, started, ended) VALUES (?, ?, ?, ?, ?, ?, ?)");
  add.run("a1", "option-order", "x", "c", "m", now - 9 * 1440, null);
  add.run("a2", "option-order", "y", "c", "m", now - 9 * 1440 + 5, now - 9 * 1440 + 30);
  add.run("a3", "option-order", "y", "c", "m", now - 60, null);
  await worker.scheduled({}, e);
  await worker.scheduled({}, e);   // twice in a day must not count twice
  assert.deepEqual(e.DB.db.prepare("SELECT id FROM sittings").all().map((r) => r.id), ["a3"]);
  const daily = e.DB.db.prepare("SELECT task, family, model, n FROM daily").all();
  assert.equal(daily.length, 1);
  assert.equal(daily[0].n, 2);
});

const KEY = "0123456789abcdef0123456789abcdef";

const as = (cookie) => ({ cookie });

test("picks are saved under a code, never the key, and read back", async () => {
  const e = signinEnv({ schema: false });   // the live database starts without the table
  const me = as(await signIn(e));
  assert.equal((await call(e, "POST", "/api/picks", { key: KEY, picks: ["s01 > s02"] })).status, 401);   // not signed in
  const r = await call(e, "POST", "/api/picks", { key: KEY, picks: ["s01 > s02", " i30>s01 ", "s01 > s01", "zz > s01", 5, "s09 > s01"] }, me);
  assert.equal(r.status, 200);
  const sent = await r.json();
  assert.equal(sent.saved, 2);
  assert.equal(sent.left_out, 4);
  assert.match(sent.code, /^[0-9a-f]{16}$/);
  const again = await (await call(e, "POST", "/api/picks", { key: KEY, picks: ["s02 > s01"] }, me)).json();
  assert.equal(again.code, sent.code);                       // same browser, same code
  const other = await (await call(e, "POST", "/api/picks", { key: "f".repeat(32), picks: ["s02 > s01"] }, me)).json();
  assert.notEqual(other.code, sent.code);
  const rows = e.DB.db.prepare("SELECT * FROM picks").all();
  assert.equal(rows.length, 3);                               // one row per sending
  assert.ok(!JSON.stringify(rows).includes(KEY));
  const list = await (await call(e, "GET", "/api/picks")).json();
  assert.equal(list.more, false);
  assert.deepEqual(list.sent.map((s) => s.id), [1, 2, 3]);
  assert.deepEqual(list.sent[0].picks, ["s01 > s02", "i30 > s01"]);
  assert.equal(list.sent[0].code, sent.code);
  assert.match(list.sent[0].at, /^\d{4}-\d\d-\d\dT\d\d:\d\dZ$/);
  const later = await (await call(e, "GET", "/api/picks?after=2")).json();
  assert.deepEqual(later.sent.map((s) => s.id), [3]);
});

test("votes for one idea are kept with the picks, and only for ideas on the list", async () => {
  const e = signinEnv();
  const r = await (await call(e, "POST", "/api/picks", { key: KEY, picks: ["+s01", " - i30 ", "+s09", "+", "++s01", "+<b>"] }, as(await signIn(e)))).json();
  assert.equal(r.saved, 2);
  assert.equal(r.left_out, 4);
  const list = await (await call(e, "GET", "/api/picks")).json();
  assert.deepEqual(list.sent[0].picks, ["+s01", "-i30"]);
});

test("reading picks back goes in blocks", async () => {
  const e = env();
  const add = e.DB.db.prepare("INSERT INTO picks (code, at, picks) VALUES ('c', 1, 's01 > s02')");
  for (let i = 0; i < 450; i++) add.run();
  let after = 0, seen = 0, more = true;
  while (more) {
    const page = await (await call(e, "GET", "/api/picks?after=" + after)).json();
    seen += page.sent.length;
    after = page.sent.length ? page.sent.at(-1).id : after;
    more = page.more;
  }
  assert.equal(seen, 450);
  assert.equal((await call(e, "GET", "/api/picks?after=-1")).status, 400);
  assert.equal((await call(e, "GET", "/api/picks?after=x")).status, 400);
});

test("bad picks are refused, never stored", async () => {
  const e = env();
  const cases = [
    [{ picks: ["s01 > s02"] }, /key/],
    [{ key: "short", picks: ["s01 > s02"] }, /key/],
    [{ key: KEY.toUpperCase(), picks: ["s01 > s02"] }, /key/],
    [{ key: KEY }, /picks/],
    [{ key: KEY, picks: [] }, /picks/],
    [{ key: KEY, picks: "s01 > s02" }, /picks/],
    [{ key: KEY, picks: Array(201).fill("s01 > s02") }, /picks/],
    [{ key: KEY, picks: ["s01 > s01", "<b> > s01", "s01 > s02 > i30"] }, /no picks/],
    [{ key: KEY, picks: ["x".repeat(9000)] }, /JSON/],
  ];
  for (const [body, why] of cases) {
    const r = await call(e, "POST", "/api/picks", body);
    assert.equal(r.status, 400, JSON.stringify(body).slice(0, 40));
    assert.match((await r.json()).error, why);
  }
  assert.equal(e.DB.db.prepare("SELECT COUNT(*) AS n FROM picks").get().n, 0);
  assert.equal((await call(env({ allow: false }), "POST", "/api/picks", { key: KEY, picks: ["s01 > s02"] })).status, 429);
  const put = await call(e, "PUT", "/api/picks", {});
  assert.equal(put.status, 405);
  assert.equal(put.headers.get("allow"), "GET, POST");
});

test("notes can no longer be added; old ones can still be collected", async () => {
  const e = env();
  assert.equal((await call(e, "POST", "/api/notes", { study: "pilot-reworded-values", kind: "question", text: "Did you try a second model?" })).status, 405);
  assert.deepEqual((await (await call(e, "GET", "/api/notes")).json()).notes, []);
  assert.equal((await call(e, "GET", "/api/notes?after=x")).status, 400);
});

// --- Sign in with GitHub ---------------------------------------------------

const SITE = "https://token-commons.token-commons.workers.dev", CB = "https://token-commons-api.token-commons.workers.dev";
function signinEnv(opts) {
  return Object.assign(env(opts), { GITHUB_CLIENT_ID: "Iv1.test", GITHUB_CLIENT_SECRET: "s3cret", CALLBACK_ORIGIN: CB });
}
const req = (e, method, url, { body, cookie } = {}) => worker.fetch(new Request(url, {
  method, body: body == null ? undefined : JSON.stringify(body), redirect: "manual",
  headers: { "content-type": "application/json", "cf-connecting-ip": "10.1.0." + (n++ % 250), ...(cookie ? { cookie } : {}) },
}), e);
const setCookie = (r, name) => (r.headers.getSetCookie().find((c) => c.startsWith(name + "=")) || "").split(";")[0];

async function signIn(e, login = "Ada-L") {
  const real = globalThis.fetch;
  globalThis.fetch = async (url, init) => {
    if (String(url).startsWith("https://github.com/login/oauth/access_token")) {
      assert.equal(JSON.parse(init.body).client_secret, "s3cret");
      return new Response(JSON.stringify({ access_token: "gho_x" }));
    }
    if (String(url) === "https://api.github.com/user") return new Response(JSON.stringify({ login, id: 7 }));
    return real(url, init);
  };
  try {
    const go = await req(e, "GET", SITE + "/api/login?back=/ideas.html");
    assert.equal(go.status, 302);
    const to = new URL(go.headers.get("location"));
    assert.equal(to.origin + to.pathname, "https://github.com/login/oauth/authorize");
    assert.equal(to.searchParams.get("redirect_uri"), CB + "/api/callback");
    const nonce = setCookie(go, "tc_nonce");
    const back = await req(e, "GET", CB + "/api/callback?code=abc&state=" + encodeURIComponent(to.searchParams.get("state")));
    assert.equal(back.status, 302);
    const loc = back.headers.get("location");
    assert.ok(loc.startsWith(SITE + "/ideas.html#signin="), loc);
    const ticket = loc.split("#signin=")[1];
    assert.equal((await req(e, "POST", SITE + "/api/session", { body: { ticket } })).status, 400);   // other browser
    const made = await req(e, "POST", SITE + "/api/session", { body: { ticket }, cookie: nonce });
    assert.equal(made.status, 200);
    assert.equal((await made.json()).login, login);
    return setCookie(made, "tc_session");
  } finally {
    globalThis.fetch = real;
  }
}

test("sign in with GitHub, then picks are sent under the name", async () => {
  const e = signinEnv();
  e.DB.db.exec("DROP TABLE picks; CREATE TABLE picks (id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT NOT NULL, at INTEGER NOT NULL, picks TEXT NOT NULL)");
  const session = await signIn(e);
  assert.deepEqual(await (await req(e, "GET", SITE + "/api/me", { cookie: session })).json(), { login: "Ada-L", signin: true });
  assert.equal((await (await req(e, "GET", SITE + "/api/me")).json()).login, null);
  const sent = await (await req(e, "POST", SITE + "/api/picks", { body: { key: KEY, picks: ["s01 > s02"] }, cookie: session })).json();
  assert.equal(sent.login, "Ada-L");
  assert.equal((await req(e, "POST", SITE + "/api/picks", { body: { key: KEY, picks: ["s02 > s01"] } })).status, 401);
  const list = await (await req(e, "GET", SITE + "/api/picks")).json();
  assert.deepEqual(list.sent.map((s) => s.login), ["Ada-L"]);
  const out = await req(e, "POST", SITE + "/api/logout", { cookie: session });
  assert.match(out.headers.getSetCookie()[0], /tc_session=;.*Max-Age=0/);
});

test("sign-in tokens can't be forged, swapped or reused elsewhere", async () => {
  const e = signinEnv();
  const session = await signIn(e);
  const [data, sig] = session.slice("tc_session=".length).split(".");
  const forged = btoa(JSON.stringify({ l: "Mallory", i: 1, k: "session", e: 9e9 })).replace(/=+$/, "") + "." + sig;
  for (const c of ["tc_session=" + forged, "tc_session=" + data, "tc_session=x.y", "tc_session=" + data + "." + sig + "x"]) {
    assert.equal((await (await req(e, "GET", SITE + "/api/me", { cookie: c })).json()).login, null, c);
  }
  // A session is not a ticket, and a ticket from another key is nothing.
  assert.equal((await req(e, "POST", SITE + "/api/session", { body: { ticket: session.split("=")[1] } })).status, 400);
  const other = await signIn(Object.assign(signinEnv(), { GITHUB_CLIENT_SECRET: "s3cret" }), "Bob");
  assert.equal((await (await req(Object.assign(signinEnv(), { GITHUB_CLIENT_SECRET: "different" }), "GET", SITE + "/api/me", { cookie: other })).json()).login, null);
  assert.equal((await req(e, "GET", "https://evil.example/api/login")).status, 400);
  assert.equal((await req(e, "GET", CB + "/api/callback?code=x&state=nonsense")).status, 400);
  const plain = env();
  assert.equal((await req(plain, "GET", SITE + "/api/login")).status, 503);
  assert.deepEqual(await (await req(plain, "GET", SITE + "/api/me")).json(), { login: null, signin: false });
});

test("a cancelled sign-in goes back to the page", async () => {
  const e = signinEnv();
  const go = await req(e, "GET", SITE + "/api/login?back=//evil.example");
  const state = new URL(go.headers.get("location")).searchParams.get("state");
  const back = await req(e, "GET", CB + "/api/callback?error=access_denied&state=" + encodeURIComponent(state));
  assert.equal(back.headers.get("location"), SITE + "/ideas.html#signin-failed=cancelled");
});

test("a GitHub page left open too long goes back to the page, not an error", async () => {
  const e = signinEnv();
  const go = await req(e, "GET", SITE + "/api/login?back=/ideas");
  const state = new URL(go.headers.get("location")).searchParams.get("state");
  const real = Date.now;
  Date.now = () => real() + 31 * 60000;
  try {
    const back = await req(e, "GET", CB + "/api/callback?code=x&state=" + encodeURIComponent(state));
    assert.equal(back.headers.get("location"), SITE + "/ideas#signin-failed=expired");
  } finally {
    Date.now = real;
  }
});

test("the run tracker: running, finished, silent, and runs per day", async () => {
  const e = env();
  const now = Math.floor(Date.now() / 60000);
  const add = e.DB.db.prepare("INSERT INTO sittings (id, task, handle, family, model, started, ended) VALUES (?, ?, ?, ?, ?, ?, ?)");
  add.run("b1", "option-order", "old", "c", "m", now - 10 * 60, null);         // never said done
  add.run("b2", "option-order", "y", "g", "m", now - 2 * 1440, now - 2 * 1440 + 40);
  e.DB.db.prepare("INSERT INTO daily (day, task, family, model, n) VALUES (?, 'option-order', 'c', 'm', 3)")
    .run(new Date((now - 3 * 1440) * 60000).toISOString().slice(0, 10));
  e.DB.db.prepare("INSERT INTO daily (day, task, family, model, n) VALUES ('2020-01-01', 'option-order', 'c', 'm', 5)").run();
  const id = (await (await call(e, "POST", "/api/started", good)).json()).id;
  const two = (await (await call(e, "POST", "/api/started", { ...good, task: "test-or-real" })).json()).id;
  assert.equal((await call(e, "POST", "/api/done", { id: two, outcome: "maybe" })).status, 400);
  assert.equal((await call(e, "POST", "/api/done", { id: two, outcome: "sent" })).status, 200);
  const t = await (await call(e, "GET", "/api/runs")).json();
  assert.equal(t.running, 1);
  assert.equal(t.total, 4 + 8);
  assert.equal(t.days.length, 30);
  assert.equal(t.today, t.days[29].n);
  assert.equal(t.days[29].day, new Date().toISOString().slice(0, 10));
  assert.equal(t.days.reduce((a, d) => a + d.n, 0), 4 + 3);
  const states = Object.fromEntries(t.runs.map((r) => [r.handle + r.task, r.state]));
  assert.equal(states["SkyeNygaardoption-order"], "running");
  assert.equal(states["SkyeNygaardtest-or-real"], "sent");
  assert.equal(states["yoption-order"], "ended");
  assert.equal(states["oldoption-order"], "silent");
  assert.equal(t.runs.find((r) => r.handle === "y").minutes, 40);
  assert.ok(!JSON.stringify(t).includes(id));                // the id is the agent's to keep
  assert.equal((await call(e, "POST", "/api/runs", {})).status, 405);
});

test("done works on a database made before the outcome column", async () => {
  const e = env();
  e.DB.db.exec("CREATE TABLE s2 AS SELECT id, task, handle, family, model, started, ended FROM sittings; DROP TABLE sittings; ALTER TABLE s2 RENAME TO sittings;");
  const id = (await (await call(e, "POST", "/api/started", good)).json()).id;
  assert.equal((await call(e, "POST", "/api/done", { id, outcome: "stopped" })).status, 200);
  assert.equal(e.DB.db.prepare("SELECT outcome FROM sittings").get().outcome, "stopped");
});
