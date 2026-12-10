#!/usr/bin/env python3
"""Dates and times for the user's AI, counted, never guessed (Grafyla, docs/DESIGN_PHASE3.md §11).

    python3 dates.py <command> '<json>'
    python3 dates.py <command> - <<'EOF'      (the JSON on standard input: safe with «'» in it)

One command, one JSON object in, one JSON object out on stdout. The answer is one of three:
  {"status": "ok", ...the result...}
  {"status": "ask", "ask": <code>, ...what to ask the user...}   — the input allows two answers
  {"status": "refuse", "reason": <code>, ...}                    — the input cannot be counted
The AI says the result in the user's language; it never puts a value of its own in place of an
«ask» or a «refuse». Dates are ISO «YYYY-MM-DD», times «HH:MM» in 24 hours, zones IANA names
(«Asia/Jerusalem»); an abbreviation — «EST», «IST», «CET», «GMT» — is asked: «EST» is New York's winter
only, «IST» is India, Israel or Ireland. «UTC» is UTC. A date without a time stays a date: it never
becomes midnight UTC.

Commands:
  now      {"tz"}                                         the clock now in that zone
  shift    {"date", "add": {"days"|"weeks"|"months"|"years": n}}   n may be negative
  between  {"from", "to"}                                 days from one date to the other, and counting both ends
  weekday  {"date"}
  convert  {"date", "time", "from_tz", "to_tz"}           the same moment in another zone
  later    {"date", "time", "tz", "add": {"hours"|"minutes": n}}   the wall clock after exactly that long
  moment   {"date", "time", "tz"}                         the exact moment for a calendar event
  recur    {"start", "every": {"days"|"weeks"|"months": n}, "count"}  the dates of a repeat
  phase    {"tz" or "today", "items": [{"name", "start", "end"?}]}    upcoming / ongoing / past
  fresh    {"tz" or "today", "checked", "max_days"}       has a record gone unchecked too long

Month arithmetic keeps the day of the month and, where that month is shorter, takes its last
day, said in the answer («clamped»): 31 January + 1 month is 28 or 29 February. A date range
includes its last day. A local time that does not exist on that date (the clock jumps forward) or
that happens twice (the clock goes back) is never picked silently: «ask», with what is known.
Only the standard library; no network; nothing about the user is kept.
"""
from __future__ import annotations

import calendar
import datetime as dt
import json
import re
import sys

DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TIME = re.compile(r"^(\d{2}):(\d{2})$")
UNITS = ("days", "weeks", "months", "years")


class Answer(Exception):
    """Carries a finished non-ok answer out of the depths of a command."""

    def __init__(self, status: str, **fields):
        super().__init__(status)
        self.body = {"status": status, **fields}


def refuse(reason: str, **fields):
    raise Answer("refuse", reason=reason, **fields)


def ask(code: str, **fields):
    raise Answer("ask", ask=code, **fields)


def need(data: dict, key: str):
    if key not in data or data[key] in (None, ""):
        refuse("missing", field=key)
    return data[key]


def zone(name):
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError, available_timezones
    if not isinstance(name, str) or not name:
        refuse("missing", field="tz")
    if "/" not in name and name != "UTC":
        # «EST» is a fixed −05:00 all year, «IST» three countries: a place is asked, never assumed
        ask("zone_is_an_abbreviation", tz=name, hint="the place: a zone like America/New_York or Asia/Jerusalem")
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        # a machine with no zone data knows no zone at all: that is not the name's fault
        if not available_timezones():
            refuse("no_zone_data_here", tz=name, hint="no time zone can be counted on this machine")
        refuse("unknown_zone", tz=name)


def date(text, field="date") -> dt.date:
    if not isinstance(text, str) or not DATE.match(text):
        refuse("not_iso_date", field=field, value=text)
    try:
        return dt.date.fromisoformat(text)
    except ValueError:
        refuse("no_such_date", field=field, value=text)


def time(text, field="time") -> dt.time:
    if not isinstance(text, str):
        refuse("missing", field=field)
    half = re.match(r"^(\d{1,2}):(\d{2})\s*([ap])\.?m\.?$", text.strip(), re.I)
    if half:                               # «7:30 pm» says which half of the day: read as 19:30
        h, mi = int(half.group(1)), int(half.group(2))
        if not 1 <= h <= 12 or mi > 59:
            refuse("no_such_time", field=field, value=text)
        return dt.time(h % 12 + (12 if half.group(3).lower() == "p" else 0), mi)
    m = TIME.match(text)
    if not m:
        # «7:30» may be morning or evening: the AI asks, it does not choose
        if re.match(r"^\d{1,2}(:\d{2})?$", text):
            ask("which_half_of_day", field=field, value=text)
        refuse("not_hh_mm", field=field, value=text)
    h, mi = int(m.group(1)), int(m.group(2))
    if h > 23 or mi > 59:
        refuse("no_such_time", field=field, value=text)
    return dt.time(h, mi)


def local(day: dt.date, at: dt.time, z) -> dt.datetime:
    """The aware moment of a wall-clock time, or «ask» when the wall clock skips or repeats it."""
    naive = dt.datetime.combine(day, at)
    a, b = naive.replace(tzinfo=z, fold=0), naive.replace(tzinfo=z, fold=1)
    if a.utcoffset() == b.utcoffset():
        return a
    back = lambda x: x.astimezone(dt.timezone.utc).astimezone(z).replace(tzinfo=None)
    if back(a) == naive and back(b) == naive:
        ask("time_happens_twice", date=day.isoformat(), time=at.strftime("%H:%M"), tz=z.key,
            options=[iso(a), iso(b)])
    utc = dt.timezone.utc
    ask("time_does_not_exist", date=day.isoformat(), time=at.strftime("%H:%M"), tz=z.key,
        hint="the clock jumps forward at that hour",
        options=sorted({iso(a.astimezone(utc).astimezone(z)), iso(b.astimezone(utc).astimezone(z))}))


def iso(x: dt.datetime) -> str:
    return x.isoformat(timespec="minutes")


def offset(x: dt.datetime) -> str:
    total = int(x.utcoffset().total_seconds() // 60)
    sign = "+" if total >= 0 else "-"
    return f"UTC{sign}{abs(total) // 60:02d}:{abs(total) % 60:02d}"


def add_months(day: dt.date, n: int) -> tuple[dt.date, bool]:
    y, m = divmod(day.month - 1 + n, 12)
    y, m = day.year + y, m + 1
    if not dt.MINYEAR <= y <= dt.MAXYEAR:
        refuse("out_of_range")
    last = calendar.monthrange(y, m)[1]
    return dt.date(y, m, min(day.day, last)), day.day > last


def count(n, field) -> int:
    if isinstance(n, bool) or not isinstance(n, int):
        refuse("not_whole_number", field=field, value=n)
    return n


def step(day: dt.date, unit: str, n: int) -> tuple[dt.date, bool]:
    if unit == "days":
        return day + dt.timedelta(days=n), False
    if unit == "weeks":
        return day + dt.timedelta(weeks=n), False
    if unit == "months":
        return add_months(day, n)
    if unit == "years":
        return add_months(day, 12 * n)
    refuse("unknown_unit", unit=unit)


def one_unit(spec, field) -> tuple[str, int]:
    if not isinstance(spec, dict) or len(spec) != 1:
        refuse("one_unit_needed", field=field, allowed=list(UNITS))
    (unit, n), = spec.items()
    if unit not in UNITS:
        refuse("unknown_unit", unit=unit, allowed=list(UNITS))
    return unit, count(n, f"{field}.{unit}")


def today(data) -> dt.date:
    if data.get("today"):
        return date(data["today"], "today")
    return dt.datetime.now(zone(data.get("tz"))).date()


def c_now(d):
    z = zone(d.get("tz"))
    t = dt.datetime.now(z)
    return {"date": t.date().isoformat(), "time": t.strftime("%H:%M:%S"),
            "weekday": t.strftime("%A"), "tz": z.key, "offset": offset(t),
            "utc": t.astimezone(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")}


def c_shift(d):
    day = date(need(d, "date"))
    unit, n = one_unit(need(d, "add"), "add")
    out, clamped = step(day, unit, n)
    return {"date": out.isoformat(), "weekday": out.strftime("%A"), "clamped": clamped}


def c_between(d):
    a, b = date(need(d, "from"), "from"), date(need(d, "to"), "to")
    n = (b - a).days
    # «from the 1st to the 10th» is 9 days apart and 10 days counting both: both are given, named
    return {"days": n, "days_counting_both_ends": n + 1 if n >= 0 else n - 1,
            "weekday_from": a.strftime("%A"), "weekday_to": b.strftime("%A")}


def c_weekday(d):
    day = date(need(d, "date"))
    return {"date": day.isoformat(), "weekday": day.strftime("%A"), "iso_weekday": day.isoweekday()}


def c_convert(d):
    day, at = date(need(d, "date")), time(need(d, "time"))
    src, dst = zone(need(d, "from_tz")), zone(need(d, "to_tz"))
    there = local(day, at, src).astimezone(dst)
    return {"from": iso(local(day, at, src)), "to": iso(there), "date": there.date().isoformat(),
            "time": there.strftime("%H:%M"), "weekday": there.strftime("%A"), "offset": offset(there),
            "day_changed": there.date() != day}


def c_later(d):
    day, at, z = date(need(d, "date")), time(need(d, "time")), zone(need(d, "tz"))
    add = need(d, "add")
    if not isinstance(add, dict) or len(add) != 1 or next(iter(add)) not in ("hours", "minutes"):
        refuse("one_unit_needed", field="add", allowed=["hours", "minutes"])
    (unit, n), = add.items()
    n = count(n, f"add.{unit}")
    start = local(day, at, z)
    end = (start.astimezone(dt.timezone.utc) + dt.timedelta(**{unit: n})).astimezone(z)
    return {"from": iso(start), "to": iso(end), "date": end.date().isoformat(), "time": end.strftime("%H:%M"),
            "weekday": end.strftime("%A"), "offset_changed": offset(start) != offset(end)}


def c_moment(d):
    day, at, z = date(need(d, "date")), time(need(d, "time")), zone(need(d, "tz"))
    x = local(day, at, z)
    return {"moment": iso(x), "offset": offset(x), "weekday": x.strftime("%A"), "tz": z.key}


def c_recur(d):
    start = date(need(d, "start"), "start")
    unit, n = one_unit(need(d, "every"), "every")
    if n <= 0:
        refuse("step_must_be_positive", value=n)
    k = count(need(d, "count"), "count")
    if not 1 <= k <= 1000:
        refuse("count_out_of_range", value=k)
    dates, clamped = [], []
    for i in range(k):
        # from the start each time, so a short month never drags the later dates
        x, c = step(start, unit, n * i)
        dates.append(x.isoformat())
        if c:
            clamped.append(x.isoformat())
    return {"dates": dates, "clamped": clamped}


def c_phase(d):
    now = today(d)
    items = need(d, "items")
    if not isinstance(items, list) or not items:
        refuse("missing", field="items")
    out = []
    for i, it in enumerate(items):
        if not isinstance(it, dict):
            refuse("not_an_object", field=f"items[{i}]")
        start = date(it.get("start"), f"items[{i}].start")
        end = date(it["end"], f"items[{i}].end") if it.get("end") else start
        if end < start:
            refuse("end_before_start", field=f"items[{i}]")
        if now < start:
            row = {"phase": "upcoming", "days_until": (start - now).days}
        elif now <= end:
            row = {"phase": "ongoing", "days_left": (end - now).days}
        else:
            row = {"phase": "past", "days_since": (now - end).days}
        out.append({"name": it.get("name"), **row})
    return {"today": now.isoformat(), "items": out}


def c_fresh(d):
    now = today(d)
    checked = date(need(d, "checked"), "checked")
    limit = count(need(d, "max_days"), "max_days")
    if limit < 0:
        refuse("must_not_be_negative", field="max_days", value=limit)
    if checked > now:
        refuse("checked_in_the_future", checked=checked.isoformat(), today=now.isoformat())
    age = (now - checked).days
    return {"today": now.isoformat(), "days_since_checked": age, "stale": age > limit}


COMMANDS = {"now": c_now, "shift": c_shift, "between": c_between, "weekday": c_weekday,
            "convert": c_convert, "later": c_later, "moment": c_moment, "recur": c_recur, "phase": c_phase,
            "fresh": c_fresh}


def run(command: str, data) -> dict:
    if command not in COMMANDS:
        return {"status": "refuse", "reason": "unknown_command", "commands": sorted(COMMANDS)}
    if not isinstance(data, dict):
        return {"status": "refuse", "reason": "input_not_an_object"}
    try:
        return {"status": "ok", **COMMANDS[command](data)}
    except Answer as a:
        return a.body


def cli(argv, runner, name: str, commands: list) -> int:
    """The command line of the three scripts: `<command> '<json>'`, or `<command> -` with the JSON on
    standard input — a quoted heredoc keeps an apostrophe («1'234», «McDonald's») out of the shell's way."""
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        print(json.dumps({"status": "refuse", "reason": "usage", "usage": f"{name} <command> '<json>' | -",
                          "commands": commands}, ensure_ascii=False))
        return 2
    raw = sys.stdin.read() if argv[1] == "-" else argv[1]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        print(json.dumps({"status": "refuse", "reason": "bad_json", "detail": str(e)}))
        return 2
    print(json.dumps(runner(argv[0], data), ensure_ascii=False))
    return 0


def main(argv=None) -> int:
    return cli(argv, run, "dates.py", sorted(COMMANDS))


if __name__ == "__main__":
    sys.exit(main())
