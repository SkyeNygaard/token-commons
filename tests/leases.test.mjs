// Tests for backend/leases.js, run with `node --test tests/` (Node 22 or later), against a
// real SQLite database in memory built from backend/schema.sql.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { DatabaseSync } from "node:sqlite";

const worker = (await import("../backend/worker.js")).default;
const { resetLeaseCaches } = await import("../backend/leases.js");
const SCHEMA = readFileSync(new URL("../backend/schema.sql", import.meta.url), "utf8");

const QUEUE = {
  tasks: [
    { id: "one", weight: 2, requires: ["replies only"], sittings: 1, path: "tasks/one/",
      pieces: [{ id: "all", left: 1, done_by: [] }] },
    { id: "split", weight: 2, requires: ["replies only"], sittings: 1, path: "tasks/split/",
      pieces: [{ id: "p1", left: 1, done_by: ["ada/claude"] }, { id: "p2", left: 1, done_by: [] }] },
    { id: "nightly", weight: 1, requires: ["scratch folder", "several runs"], sittings: 3, path: "tasks/nightly/",
      pieces: [{ id: "all", left: 2, done_by: [] }] },
  ],
};
const FINDINGS = { in_progress: [{ id: "big-study", open: [{ id: "o1", what: "a" }, { id: "o2", what: "b" }] }] };

function d1() {
  const db = new DatabaseSync(":memory:");
  db.exec(SCHEMA);
  const statement = (sql, args = []) => ({
    bind: (...a) => statement(sql, a),
    run: async () => { db.prepare(sql).run(...args); return { success: true }; },
    all: async () => ({ results: db.prepare(sql).all(...args) }),
    first: async (col) => { const row = db.prepare(sql).get(...args); return row ? (col ? row[col] : row) : null; },
  });
  return { db, prepare: (sql) => statement(sql), batch: async (list) => { for (const s of list) await s.run(); } };
}

function env(queue = QUEUE) {
  resetLeaseCaches();
  const limiter = { limit: async () => ({ success: true }) };
  const file = (u) => String(u).endsWith("/data/queue.json") ? queue
    : String(u).endsWith("/data/findings.json") ? FINDINGS : { tasks: queue.tasks };
  return { DB: d1(), LIMIT: limiter, READ_LIMIT: limiter, PICKS_LIMIT: limiter,
           ASSETS: { fetch: async (u) => new Response(JSON.stringify(file(u))) } };
}

let n = 0;
const call = async (e, method, path, body) => {
  const r = await worker.fetch(new Request("https://x.test" + path, {
    method, body: body == null ? undefined : JSON.stringify(body),
    headers: { "content-type": "application/json", "cf-connecting-ip": "10.1.0." + (n++ % 250) },
  }), e);
  return { status: r.status, body: await r.json() };
};
const ask = (e, extra = {}) => call(e, "POST", "/api/lease",
  { handle: "ada", family: "claude", model: "claude-opus-5-5", ...extra });
const later = (e, mins) => e.DB.db.exec(`UPDATE leases SET taken = taken - ${mins}, until = until - ${mins},
  ended = ended - ${mins}`);

test("a lease hands out a free piece, shows it in public and as running", async () => {
  const e = env();
  const got = await ask(e);
  assert.equal(got.status, 200);
  assert.match(got.body.lease, /^[0-9a-f]{16}$/);
  // ada has done split/p1 with a claude model already, and nightly needs more than replies
  assert.ok(["one", "split"].includes(got.body.task));
  if (got.body.task === "split") assert.equal(got.body.piece, "p2");
  else assert.equal(got.body.piece, null);
  const list = (await call(e, "GET", "/api/leases")).body;
  assert.equal(list.held.length, 1);
  assert.equal(list.held[0].handle, "ada");
  assert.equal(list.held[0].status, "held");
  assert.ok(!("id" in list.held[0]) && !("lease" in list.held[0]), "the lease id lets you end it, so it is never shown");
  const running = (await call(e, "GET", "/api/running")).body;
  assert.equal(running.running.length, 1);
  assert.equal(running.running[0].task, got.body.task);
});

test("held pieces are not handed out twice until all are held", async () => {
  const e = env();
  const a = await ask(e, { handle: "bo" });
  const b = await ask(e, { handle: "cy" });
  const c = await ask(e, { handle: "di" });
  const pieces = [a, b, c].map((x) => x.body.task + "/" + (x.body.piece || "all"));
  assert.equal(new Set(pieces).size, 3, pieces.join(" "));
  assert.ok([a, b, c].every((x) => !x.body.doubled));
  const d = await ask(e, { handle: "ed" });            // everything free is held: doubled, never blocked
  assert.equal(d.status, 200);
  assert.ok(Array.isArray(d.body.doubled) && d.body.doubled.length === 1);
});

test("sending ends the lease and the run; the piece stays held until it is taken in", async () => {
  const e = env({ tasks: [QUEUE.tasks[0]] });
  const a = await ask(e, { handle: "bo" });
  assert.deepEqual((await call(e, "POST", "/api/lease/end", { id: a.body.lease, outcome: "sent" })).body, { ok: true });
  assert.equal((await call(e, "GET", "/api/running")).body.running.length, 0);
  const list = (await call(e, "GET", "/api/leases")).body;
  assert.equal(list.held.length, 0);
  assert.equal(list.recent[0].status, "sent");
  assert.ok((await ask(e, { handle: "cy" })).body.doubled, "a sent result still holds its piece");
  // once the result is filed, the queue lists bo as done and the piece is free again
  const e2 = env({ tasks: [{ ...QUEUE.tasks[0], pieces: [{ id: "all", left: 1, done_by: ["bo/claude"] }] }] });
  const b = await ask(e2, { handle: "bo" });
  assert.ok(b.body.none, "bo has done it");
});

test("a dropped or run-out lease frees its piece", async () => {
  const e = env({ tasks: [QUEUE.tasks[0]] });
  const a = await ask(e, { handle: "bo" });
  await call(e, "POST", "/api/lease/end", { id: a.body.lease, outcome: "dropped" });
  assert.ok(!(await ask(e, { handle: "cy" })).body.doubled);
  later(e, 5 * 60);                                     // cy's lease runs out after four hours
  const list = (await call(e, "GET", "/api/leases")).body;
  assert.equal(list.held.length, 0);
  assert.deepEqual(list.recent.map((r) => r.status).sort(), ["dropped", "ran out"]);
  assert.ok(!(await ask(e, { handle: "di" })).body.doubled);
  const closed = (await call(e, "GET", "/api/leases?closed_after=2020-01-01T00:00Z")).body;
  assert.equal(closed.closed.length, 2);
  assert.ok(closed.closed.every((r) => r.closed && !("id" in r)));
});

test("a piece that takes several runs is held a day and picked up again by the next run", async () => {
  const e = env({ tasks: [QUEUE.tasks[2]] });
  assert.ok((await ask(e)).body.none, "replies only is not enough");
  const allows = ["scratch folder", "several runs"];
  const a = await ask(e, { allows });
  assert.equal(a.body.task, "nightly");
  later(e, 20 * 60);                                    // the next night, still held
  const b = await ask(e, { allows });
  assert.equal(b.body.lease, a.body.lease);
  assert.equal(b.body.resumed, true);
  assert.notEqual(b.body.run, a.body.run);
  const renewed = await call(e, "POST", "/api/lease", { renew: a.body.lease });
  assert.equal(renewed.status, 200);
  later(e, 31 * 60);
  assert.equal((await call(e, "POST", "/api/lease", { renew: a.body.lease })).status, 409);
});

test("study items: one holder each, and a named item someone holds is refused", async () => {
  const e = env();
  const a = await ask(e, { study: "big-study" });
  assert.equal(a.body.item, "o1");
  assert.equal(a.body.run, undefined);
  const b = await ask(e, { handle: "bo", study: "big-study", item: "o1" });
  assert.equal(b.status, 409);
  assert.equal(b.body.held.handle, "ada");
  assert.equal((await ask(e, { handle: "bo", study: "big-study" })).body.item, "o2");
  assert.ok((await ask(e, { handle: "cy", study: "big-study" })).body.none);
  assert.equal((await ask(e, { study: "nope" })).status, 400);
  assert.equal((await ask(e, { study: "big-study", item: "o9" })).status, 400);
  const held = (await call(e, "GET", "/api/leases")).body.held;
  assert.deepEqual(held.map((h) => h.study + "/" + h.piece).sort(), ["big-study/o1", "big-study/o2"]);
});

test("one name holds at most three pieces", async () => {
  const many = { tasks: [1, 2, 3, 4].map((i) => ({ id: "t" + i, weight: 1, requires: [], path: `tasks/t${i}/`,
                                                    pieces: [{ id: "all", left: 1, done_by: [] }] })) };
  const e = env(many);
  for (let i = 0; i < 3; i++) assert.equal((await ask(e)).status, 200);
  const r = await ask(e);
  assert.equal(r.status, 409);
  assert.equal(r.body.held.length, 3);
});

test("bad input is refused with a reason, never stored", async () => {
  const e = env();
  for (const [body, why] of [
    [{ handle: "-x", family: "claude", model: "m" }, /handle/],
    [{ handle: "ada", family: "llama", model: "m" }, /family/],
    [{ handle: "ada", family: "claude", model: "<b>" }, /model/],
    [{ handle: "ada", family: "claude", model: "m", study: "../x" }, /study/],
    [{ renew: "zz" }, /lease/],
  ]) {
    const r = await call(e, "POST", "/api/lease", body);
    assert.equal(r.status, 400);
    assert.match(r.body.error, why);
  }
  assert.equal((await call(e, "POST", "/api/lease/end", { id: "0123456789abcdef", outcome: "won" })).status, 400);
  assert.equal((await call(e, "POST", "/api/lease/end", { id: "0123456789abcdef", outcome: "sent" })).status, 200);
  assert.equal((await call(e, "GET", "/api/leases?closed_after=soon")).status, 400);
  assert.equal((await call(e, "GET", "/api/lease")).status, 405);
  assert.equal((await call(e, "GET", "/api/leases")).body.held.length, 0);
});
