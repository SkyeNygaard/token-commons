-- Token Commons tracking backend: what is running now. Display only.
-- Nothing here affects results, scores or the order of ideas.
CREATE TABLE IF NOT EXISTS sittings (
  id      TEXT PRIMARY KEY,      -- random, handed back to the sitting
  task    TEXT NOT NULL,         -- a task id on the list
  handle  TEXT NOT NULL,         -- GitHub name, as the sitting gave it (not verified)
  family  TEXT NOT NULL,         -- c, g, m (Gemini) or o
  model   TEXT NOT NULL,
  started INTEGER NOT NULL,      -- minutes since 1970, UTC
  ended   INTEGER,               -- null while running
  outcome TEXT                   -- sent, stopped, or null (not said); worker.js adds it if missing
);
CREATE INDEX IF NOT EXISTS sittings_started ON sittings (started);

-- Rows older than a week are folded in here once a day and deleted.
CREATE TABLE IF NOT EXISTS daily (
  day    TEXT NOT NULL,          -- YYYY-MM-DD, UTC
  task   TEXT NOT NULL,
  family TEXT NOT NULL,
  model  TEXT NOT NULL,
  n      INTEGER NOT NULL,
  PRIMARY KEY (day, task, family, model)
);

-- Picks sent from the Ideas page: one row per sending. `code` comes from a key
-- only the sender's browser knows, so it names nobody; `login` is their GitHub
-- name if they signed in with GitHub (DESIGN §20).
-- The Worker also makes this table on first use.
CREATE TABLE IF NOT EXISTS picks (
  id    INTEGER PRIMARY KEY AUTOINCREMENT,
  code  TEXT NOT NULL,           -- 16 hex digits of SHA-256(the browser's key)
  at    INTEGER NOT NULL,        -- minutes since 1970, UTC
  picks TEXT NOT NULL,           -- lines like "s05 > s12": the first was preferred
  login TEXT                     -- GitHub name if signed in, else null
);

-- Notes from readers on a study or finding (worker.js makes this table itself if it is missing).
CREATE TABLE IF NOT EXISTS notes (
  id    INTEGER PRIMARY KEY AUTOINCREMENT,
  study TEXT NOT NULL,             -- a study's id
  kind  TEXT NOT NULL,             -- question, problem, evidence or help
  text  TEXT NOT NULL,             -- public; 10 to 1500 characters
  name  TEXT NOT NULL,             -- what they chose to be called, may be empty
  at    INTEGER NOT NULL           -- minutes since 1970, UTC
);

-- Leases (leases.js): one piece of work handed to one run and held in public
-- until it is sent, dropped, or runs out. The Worker also makes this table on first use.
CREATE TABLE IF NOT EXISTS leases (
  id      TEXT PRIMARY KEY,      -- random; lets the holder renew or end it, never shown
  work    TEXT NOT NULL,         -- a task id, or "study:<id>"
  piece   TEXT NOT NULL,         -- a piece of the task ("all" if it has none), or a study's open item
  handle  TEXT NOT NULL,         -- GitHub name, as the run gave it (not verified)
  family  TEXT NOT NULL,         -- c, g, m (Gemini) or o
  model   TEXT NOT NULL,
  taken   INTEGER NOT NULL,      -- minutes since 1970, UTC
  until   INTEGER NOT NULL,      -- held until then unless renewed or ended
  hold    INTEGER NOT NULL,      -- minutes one renewal holds it for
  ended   INTEGER,               -- null while held
  outcome TEXT,                  -- sent or dropped
  run     TEXT                   -- the sittings row shown as running, for task leases
);
