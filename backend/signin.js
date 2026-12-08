// Sign in with GitHub, for the Ideas page. Free: a GitHub OAuth app and this Worker.
//
//   GET  /api/login?back=/ideas.html  -> off to GitHub, which comes back to /api/callback
//   GET  /api/callback                -> back to the page with a short-lived ticket in the #hash
//   POST /api/session  {"ticket"}     -> sets the sign-in cookie on the site the person is on
//   GET  /api/me                      -> {"login": name or null, "signin": true if set up}
//   POST /api/logout                  -> clears it
//
// GitHub only allows one address to come back to, and the site has more than one
// (two workers.dev names), so GitHub always comes back to CALLBACK_ORIGIN, which
// sends the person on to the site they started from with a ticket. The ticket only works
// in the browser that started, which holds a matching nonce cookie.
//
// Nothing is kept from GitHub but the name and number: the access token is used once to
// read them and then dropped. No permissions are asked for. Cookies are signed with a key
// made from GITHUB_CLIENT_SECRET, so no database is involved.
//
// Set up: GITHUB_CLIENT_ID and CALLBACK_ORIGIN in wrangler.jsonc "vars", and
// `npx wrangler secret put GITHUB_CLIENT_SECRET` (docs/history/design-notes.md §20).

const DAY = 86400;
const SESSION_DAYS = 90;
const LOGIN = /^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$/;
const BACK = /^\/[A-Za-z0-9._\/-]{0,100}$/;
const SITES = [
  "https://token-commons.token-commons.workers.dev",
  "https://token-commons-api.token-commons.workers.dev",
];

const enc = new TextEncoder();
const b64u = (bytes) => btoa(String.fromCharCode(...bytes)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const unb64u = (s) => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0));
const now = () => Math.floor(Date.now() / 1000);
const hex = (n) => [...crypto.getRandomValues(new Uint8Array(n))].map((x) => x.toString(16).padStart(2, "0")).join("");

export const signinReady = (env) => Boolean(env.GITHUB_CLIENT_ID && env.GITHUB_CLIENT_SECRET && env.CALLBACK_ORIGIN);

async function hmacKey(env) {
  return crypto.subtle.importKey("raw", enc.encode("token-commons sign-in:" + env.GITHUB_CLIENT_SECRET),
    { name: "HMAC", hash: "SHA-256" }, false, ["sign", "verify"]);
}

// A signed token: base64url(JSON) "." base64url(HMAC). `k` says what kind it is, so one
// kind can never be used as another.
async function seal(env, kind, body, seconds) {
  const data = b64u(enc.encode(JSON.stringify({ ...body, k: kind, e: now() + seconds })));
  const sig = new Uint8Array(await crypto.subtle.sign("HMAC", await hmacKey(env), enc.encode(data)));
  return data + "." + b64u(sig);
}

async function open(env, kind, token, anyAge = false) {
  if (typeof token !== "string" || token.length > 2000 || !signinReady(env)) return null;
  const [data, sig] = token.split(".");
  if (!data || !sig) return null;
  try {
    const ok = await crypto.subtle.verify("HMAC", await hmacKey(env), unb64u(sig), enc.encode(data));
    if (!ok) return null;
    const body = JSON.parse(new TextDecoder().decode(unb64u(data)));
    return body.k === kind && (anyAge || body.e > now()) ? body : null;
  } catch {
    return null;
  }
}

function cookies(request) {
  const out = {};
  for (const part of (request.headers.get("cookie") || "").split(";")) {
    const i = part.indexOf("=");
    if (i > 0) out[part.slice(0, i).trim()] = part.slice(i + 1).trim();
  }
  return out;
}

const cookie = (name, value, seconds, path = "/") =>
  `${name}=${value}; Path=${path}; Max-Age=${seconds}; HttpOnly; Secure; SameSite=Lax`;

function sites(env) {
  return env.SITE_ORIGINS ? String(env.SITE_ORIGINS).split(",").map((s) => s.trim()) : SITES;
}

function redirect(to, setCookies = []) {
  const headers = new Headers({ location: to, "cache-control": "no-store" });
  for (const c of setCookies) headers.append("set-cookie", c);
  return new Response(null, { status: 302, headers });
}

function reply(body, status = 200, setCookies = []) {
  const headers = new Headers({ "content-type": "application/json; charset=utf-8", "cache-control": "no-store" });
  for (const c of setCookies) headers.append("set-cookie", c);
  return new Response(JSON.stringify(body), { status, headers });
}

// The GitHub name of whoever sent this request, or null.
export async function signedIn(request, env) {
  const s = await open(env, "session", cookies(request).tc_session);
  return s && LOGIN.test(s.l) ? s.l : null;
}

async function login(request, env) {
  if (!signinReady(env)) return reply({ error: "sign-in isn't set up yet" }, 503);
  const url = new URL(request.url);
  if (!sites(env).includes(url.origin)) return reply({ error: "unknown site" }, 400);
  const back = url.searchParams.get("back") || "/ideas.html";
  const nonce = hex(16);
  const state = await seal(env, "state", { o: url.origin, b: BACK.test(back) && !back.startsWith("//") ? back : "/ideas.html", n: nonce }, 1800);
  const to = new URL("https://github.com/login/oauth/authorize");
  to.search = new URLSearchParams({ client_id: env.GITHUB_CLIENT_ID, redirect_uri: env.CALLBACK_ORIGIN + "/api/callback",
                                    state, allow_signup: "true" });
  return redirect(to.toString(), [cookie("tc_nonce", nonce, 1800, "/api")]);
}

async function callback(request, env, fetcher) {
  const url = new URL(request.url);
  const s = await open(env, "state", url.searchParams.get("state"), true);
  if (!s || !sites(env).includes(s.o)) return reply({ error: "sign-in expired, try again" }, 400);
  // A GitHub page left open too long: go back to the page, which says to try again.
  if (s.e <= now()) return redirect(s.o + s.b + "#signin-failed=expired");
  const back = (problem) => redirect(s.o + s.b + "#signin-failed=" + problem);
  const code = url.searchParams.get("code");
  if (!code) return back("cancelled");
  const t = await fetcher("https://github.com/login/oauth/access_token", {
    method: "POST",
    headers: { accept: "application/json", "content-type": "application/json", "user-agent": "token-commons" },
    body: JSON.stringify({ client_id: env.GITHUB_CLIENT_ID, client_secret: env.GITHUB_CLIENT_SECRET, code,
                           redirect_uri: env.CALLBACK_ORIGIN + "/api/callback" }),
  }).then((r) => r.json()).catch(() => ({}));
  if (!t.access_token) return back("github");
  const user = await fetcher("https://api.github.com/user", {
    headers: { authorization: "Bearer " + t.access_token, accept: "application/vnd.github+json", "user-agent": "token-commons" },
  }).then((r) => r.json()).catch(() => ({}));
  if (!LOGIN.test(String(user.login || ""))) return back("github");
  const ticket = await seal(env, "ticket", { l: user.login, i: user.id, n: s.n }, 120);
  return redirect(s.o + s.b + "#signin=" + ticket);
}

async function session(request, env) {
  let b = null;
  try { b = await request.json(); } catch {}
  const t = await open(env, "ticket", b && b.ticket);
  if (!t || t.n !== cookies(request).tc_nonce) return reply({ error: "sign-in expired, try again" }, 400);
  const s = await seal(env, "session", { l: t.l, i: t.i }, SESSION_DAYS * DAY);
  return reply({ login: t.l }, 200, [cookie("tc_session", s, SESSION_DAYS * DAY), cookie("tc_nonce", "", 0, "/api")]);
}

// Returns a response for the sign-in paths, or null for anything else.
export async function signin(request, env, pathname, fetcher = fetch) {
  const m = request.method;
  if (pathname === "/api/login" && m === "GET") return login(request, env);
  if (pathname === "/api/callback" && m === "GET") return callback(request, env, fetcher);
  if (pathname === "/api/session" && m === "POST") return session(request, env);
  if (pathname === "/api/me" && m === "GET") return reply({ login: await signedIn(request, env), signin: signinReady(env) });
  if (pathname === "/api/logout" && m === "POST") return reply({ ok: true }, 200, [cookie("tc_session", "", 0)]);
  return null;
}
