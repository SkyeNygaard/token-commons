#!/usr/bin/env python3
"""Token Commons pacing rule: may donated work run right now?

Pure logic, standard library only, no network, no model calls.

    python3 pace.py            # self-check + a simulated week for four kinds of owner

The rule: donated work never uses allowance you could still use yourself. For
each allowance window it holds back what you could burn, at your own fastest
usual pace, in the time left before the reset. So it works late in a window,
closer to the reset the faster you usually work. It never takes a 5-hour window
past 85% or a weekly window past 90%, and never runs while you are using the
tool yourself.

The promise this buys: whenever you come back, what is left in the window
covers your fastest usual pace until it resets.
"""
from __future__ import annotations   # stock macOS ships Python 3.9

from dataclasses import dataclass, field

HOUR, DAY = 3600.0, 86400.0


@dataclass
class Window:
    """One allowance window as the provider reports it."""
    name: str
    used: float                # percent used right now, 0-100 (you + donated)
    resets_at: float | None    # epoch seconds; None = no window is open
    length: float              # seconds: 5 hours, 7 days, 30 days ...
    donated: float = 0.0       # percent of this window that donated work used

    @property
    def short(self):           # the 5-hour kind, as opposed to weekly/monthly
        return self.length <= DAY


@dataclass
class Config:
    stop_short: float = 85.0     # never take a 5-hour window past this
    stop_long: float = 90.0      # never take a weekly/monthly window past this
    active_minutes: float = 15   # you used the tool this recently -> never run
    # Your fastest usual pace, percent of the window per hour. Learned from your
    # own usage; until then these cautious guesses apply.
    short_rate: float = 34.0     # guess: you can finish a 5-hour window in ~3 hours
    long_rate: float | None = None   # None = guess: 1.5 times an even pace through the window
    later: float = 1.0           # >1 holds back more, pushing work closer to the reset
    long_donation_cap: float = 100.0  # optional: most of a weekly window to donate
    open_windows: bool = True    # may donated work start a 5-hour window when none is open


@dataclass
class Decision:
    go: bool
    reason: str
    wait: float = 0.0            # seconds until it is worth asking again
    notes: list = field(default_factory=list)


def _rate(w: Window, cfg: Config) -> float:
    """Percent of this window per second the owner could still burn."""
    if w.short:
        per_hour = cfg.short_rate
    else:
        per_hour = cfg.long_rate if cfg.long_rate is not None else 150.0 / (w.length / HOUR)
    return cfg.later * per_hour / HOUR


def ceiling(w: Window, now: float, cfg: Config, awake_left: float | None = None) -> float:
    """Highest total usage donated work may bring this window to, right now.
    awake_left: seconds before the reset during which the owner might be working
    (time they are asleep does not need holding back). Default: all of it."""
    stop = cfg.stop_short if w.short else cfg.stop_long
    left = w.resets_at - now if awake_left is None else awake_left
    return min(stop, 100.0 - _rate(w, cfg) * left)


def awake_seconds(start: float, end: float, asleep, step: float = 600) -> float:
    """Seconds between start and end outside the owner's sleeping hours.
    asleep: (from_hour, to_hour) on a 24-hour clock, may wrap midnight; None = never."""
    if asleep is None:
        return end - start
    a, b = asleep
    is_asleep = lambda h: (a <= h < b) if a < b else (h >= a or h < b)
    return sum(step for s in range(int(start), int(end), int(step)) if not is_asleep((s % DAY) / HOUR))


def decide(windows, now, idle_minutes, step_cost, cfg=Config(), asleep=None) -> Decision:
    """step_cost: {window name: percent one step of donated work is expected to use}.
    asleep: the owner's sleeping hours, used for the 5-hour window only."""
    if idle_minutes < cfg.active_minutes:
        return Decision(False, "you are using it", cfg.active_minutes * 60)
    waits, notes = [], []
    for w in windows:
        cost = step_cost.get(w.name, 0.0)
        stop = cfg.stop_short if w.short else cfg.stop_long
        if w.resets_at is None or now >= w.resets_at:          # nothing open
            if w.short and not cfg.open_windows:
                return Decision(False, f"{w.name}: no window open (set not to open one)", 600)
            notes.append(f"{w.name}: opens a new window")
            continue
        if w.used + cost > stop:
            return Decision(False, f"{w.name}: at the stop line ({w.used:.0f}% of {stop:.0f}%)",
                            w.resets_at - now)
        if not w.short and w.donated + cost > cfg.long_donation_cap:
            return Decision(False, f"{w.name}: donated share for this period is used up",
                            w.resets_at - now)
        left = awake_seconds(now, w.resets_at, asleep) if w.short else w.resets_at - now
        cap = ceiling(w, now, cfg, left)
        if w.used + cost > cap:
            waits.append((left - (100.0 - w.used - cost) / _rate(w, cfg), w.name, cap))
    if waits:
        wait, name, cap = max(waits)
        return Decision(False, f"{name}: holding it for you (line is at {max(cap, 0):.0f}%)",
                        max(wait, 60), notes)
    return Decision(True, "spare on every window", 0, notes)


def must_stop(windows, cfg=Config()) -> bool:
    """Checked while a step runs: stop at once if any window reached its stop line."""
    return any(w.resets_at is not None and
               w.used >= (cfg.stop_short if w.short else cfg.stop_long) for w in windows)


# ---------------------------------------------------------------------------
# A simulated week. Assumptions are stated in the table it prints.
# ---------------------------------------------------------------------------

def simulate(sessions, donate, burn_per_hour, week_per_window, cfg=Config(), tick=600,
             fire_hours=None, follow_up=False, asleep=None, check_cost=0.5, max_sitting=3.0):
    """sessions: [(start_hour, hours, percent_of_5h_window_per_hour)] across 7 days.
    burn_per_hour: how fast donated work uses the 5-hour window.
    week_per_window: percent of the weekly allowance one full 5-hour window costs.
    fire_hours: None = a free script asks every tick. A list of clock hours = the agent's
      own scheduled task fires then; each firing costs check_cost percent of a 5-hour
      window, starts a window if none is open, and becomes a sitting of up to
      max_sitting hours if the rule allows.
    follow_up: a firing that is told "not yet" books one extra firing for when the
      rule expects to allow it.
    Returns totals plus how long the owner was locked out."""
    short = Window("5-hour", 0, None, 5 * HOUR)
    week = Window("weekly", 0, 7 * DAY, 7 * DAY)
    own = donated = blocked = 0.0
    last_own, peak, broke, fires = -1e9, 0.0, 0, 0
    sitting_until, booked = None, None
    step = burn_per_hour * tick / HOUR
    wk = lambda pct: pct * week_per_window / 100

    def spend(pct, now):
        nonlocal donated
        if short.resets_at is None:
            short.resets_at = now + short.length
        short.used += pct
        week.used += wk(pct)
        week.donated += wk(pct)
        donated += wk(pct)

    for now in range(0, int(7 * DAY), tick):
        if short.resets_at is not None and now >= short.resets_at:
            short.used, short.resets_at = 0.0, None
        working = next((s for s in sessions if s[0] * HOUR <= now < (s[0] + s[1]) * HOUR), None)
        due = False
        if donate and fire_hours is not None and sitting_until is None:
            slot = round((now % DAY) / tick)
            due = any(round(h * HOUR / tick) == slot for h in fire_hours) or (booked is not None and now >= booked)
            if due:                                  # it fires even while the owner works
                booked = None
                fires += 1
                if short.used + check_cost <= 100 and week.used + wk(check_cost) <= 100:
                    spend(check_cost, now)
                else:
                    due = False                      # at a limit: the firing fails, nothing happens
        if working:
            sitting_until = None                     # the sitting notices and stops
            use = working[2] * tick / HOUR
            if short.used + use > 100 or week.used + wk(use) > 100:
                blocked += tick                      # owner hit a limit and has to wait
            else:
                if short.resets_at is None:
                    short.resets_at = now + short.length
                short.used += use
                week.used += wk(use)
                own += wk(use)
            last_own = now
            continue
        if not donate:
            continue
        if fire_hours is not None:
            if due:
                sitting_until = now + max_sitting * HOUR
            if sitting_until is None or now >= sitting_until:
                sitting_until = None
                continue
        idle = (now - last_own) / 60 if fire_hours is None else 1e9   # an agent cannot see this
        cost = {"5-hour": step, "weekly": wk(step)}
        d = decide([short, week], now, idle, cost, cfg, asleep)
        if not d.go:
            if fire_hours is not None:
                sitting_until = None
                if follow_up and short.resets_at is not None and now + d.wait < short.resets_at:
                    booked = now + d.wait
            continue
        opened = short.resets_at is None
        spend(step, now)
        peak = max(peak, short.used)
        # the promise: what is left covers the owner's fastest pace for the waking time left
        left_h = awake_seconds(now + tick, short.resets_at, asleep) / HOUR
        if not opened and 100 - short.used < cfg.later * cfg.short_rate * left_h - 1e-6:
            broke += 1
        assert short.used <= cfg.stop_short + check_cost and week.used <= cfg.stop_long + check_cost
    return dict(own=own, donated=donated, blocked_min=blocked / 60, peak=peak, broke=broke,
                fires_per_day=fires / 7)


OWNERS = {
    # name: (sessions, fastest pace in percent of a 5-hour window per hour)
    # a few intense evenings, most of the week idle (close to this Mac's real week)
    "bursty, light": ([(d * 24 + 19, 2.5, 34) for d in (0, 2, 3, 5)], 34),
    # weekdays 9-12 and 13-17 at a moderate rate
    "steady 9-to-5": ([(d * 24 + h, n, 14) for d in range(5) for h, n in ((9, 3), (13, 4))], 14),
    # long heavy days, every day: regularly runs into the 5-hour limit
    "heavy": ([(d * 24 + h, n, 30) for d in range(7) for h, n in ((8, 4), (13, 5), (20, 3))], 30),
    # works faster than the cautious first guess: the case the guess gets wrong
    "faster than guessed": ([(d * 24 + 10, 2, 48) for d in range(5)], 48),
}


def demo():
    cfg = Config()
    t0 = 1_000_000.0
    w = lambda used, hours_left: Window("5-hour", used, t0 + hours_left * HOUR, 5 * HOUR)
    cost = {"5-hour": 2.0}
    assert not decide([w(10, 0.2)], t0, 5, cost, cfg).go               # you are using it
    assert not decide([w(84, 0.2)], t0, 600, cost, cfg).go             # would cross 85%
    assert decide([w(40, 1)], t0, 600, cost, cfg).go                   # 1h left: line at 66%
    assert not decide([w(40, 2)], t0, 600, cost, cfg).go               # 2h left: line at 32%
    assert not decide([w(0, 4)], t0, 600, cost, cfg).go                # early in a window: wait
    assert decide([w(80, 0.25)], t0, 600, cost, cfg).go                # last minutes: up to 85%
    slow = Config(short_rate=14)                                       # a slower owner frees more
    assert decide([w(40, 2)], t0, 600, cost, slow).go
    assert decide([Window("5-hour", 0, None, 5 * HOUR)], t0, 600, cost, cfg).go      # may open
    assert not decide([Window("5-hour", 0, None, 5 * HOUR)], t0, 600, cost,
                      Config(open_windows=False)).go
    wk = lambda used, days_left, donated=0.0: Window("weekly", used, t0 + days_left * DAY, 7 * DAY, donated)
    both = {"5-hour": 2, "weekly": .2}
    assert decide([w(40, 1), wk(20, 3)], t0, 600, both, cfg).go        # week: 20% used, line 36%
    assert not decide([w(40, 1), wk(40, 3)], t0, 600, both, cfg).go    # week: 40% used, line 36%
    assert not decide([w(40, 1), wk(89.9, 0.1)], t0, 600, both, cfg).go  # week: would cross 90%
    assert not decide([w(40, 1), wk(20, 3, 29.9)], t0, 600, both, Config(long_donation_cap=30)).go
    assert must_stop([w(85, 1)]) and not must_stop([w(84.9, 1)])
    d = decide([w(40, 2)], t0, 600, cost, cfg)
    assert 0 < d.wait < 2 * HOUR, d                                    # says when to ask again

    at = lambda hour, used, hours_left: ([Window("5-hour", used, (hour + hours_left) * HOUR, 5 * HOUR)],
                                         hour * HOUR, 600, cost, cfg, (23.5, 8))
    assert decide(*at(2, 60, 4)).go          # 2am, resets 6am, asleep until 8: nothing to hold back
    assert decide(*at(6, 20, 4)).go          # 6am, resets 10am: holds 2 waking hours, line 32%
    assert not decide(*at(6, 40, 4)).go      # same, but already above that line
    assert not decide(*at(6, 0, 4.9)).go     # 6am, resets 10:54: holds nearly 3 waking hours

    print("Self-check passed.\n")
    print("Simulated week. Assumed: one full 5-hour window costs 8% of the weekly allowance;")
    print("donated work uses 10% of a 5-hour window per hour; the owner sleeps 23:30 to 8:00;")
    print("each firing of the agent's own scheduled task costs 0.5% of a 5-hour window and a")
    print("sitting lasts at most 3 hours. Each owner's pace is taken as already learned.\n")
    asleep = (23.5, 8)
    ways = [
        ("free script, every 10 min", dict()),
        ("agent, every 10 min",       dict(fire_hours=[m / 6 for m in range(144)])),
        ("agent, every 3 hours",      dict(fire_hours=[0.5, 3.5, 6.5, 9.5, 12.5, 15.5, 18.5, 21.5])),
        ("agent, 2 night + 2 day",    dict(fire_hours=[23.5, 4.5, 12.5, 17.5])),
        ("  ... plus a follow-up",    dict(fire_hours=[23.5, 4.5, 12.5, 17.5], follow_up=True)),
        ("agent, 2 at night only",    dict(fire_hours=[23.5, 4.5])),
        ("agent, 2 by day only",      dict(fire_hours=[12.5, 17.5], follow_up=True)),
    ]
    head = f"{'owner':<21}{'how it is scheduled':<27}{'firings a day':>14}{'you used':>10}{'donated':>9}{'extra wait':>12}{'promise':>9}"
    print(head + "\n" + "-" * len(head))
    for name, (sessions, pace) in OWNERS.items():
        per_day = max(sum(n * r for s, n, r in sessions if s // 24 == d) for d in range(7)) * 8 / 100
        learned = Config(short_rate=pace, long_rate=per_day / 24)   # heaviest day, percent of week
        base = simulate(sessions, False, 0, 8)
        for label, kw in ways:
            r = simulate(sessions, True, 10, 8, learned, asleep=asleep, **kw)
            fires = f"{r['fires_per_day']:.0f}" if kw else "(144 checks)"
            print(f"{name:<21}{label:<27}{fires:>14}{r['own']:>9.0f}%{r['donated']:>8.0f}%"
                  f"{r['blocked_min'] - base['blocked_min']:>+8.0f} min{'kept' if not r['broke'] else 'BROKEN':>9}")
        print()
    print("you used / donated: percent of the weekly allowance.  extra wait: change in minutes the")
    print("owner spent stuck at a limit, against the same week with no donation.  promise: after")
    print("donated work, what was left always covered the owner's pace for the waking time left.")


def table(pace: float, stop: float = 85.0) -> str:
    """The rule as a lookup table for an agent to read: waking hours left -> line."""
    rows = [(h / 2, max(0.0, min(stop, 100.0 - pace * h / 2))) for h in range(0, 11)]
    return "\n".join(f"  {h:>3.1f} h left: up to {v:>2.0f}%" for h, v in rows)


if __name__ == "__main__":
    demo()
