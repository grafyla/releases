#!/usr/bin/env python3
"""Checks around a record the user's AI writes (Grafyla): read the number right, write what the paper
says, and confirm what was written — never «matched» on the AI's own say-so.

    python3 record.py <command> '<json>'
    python3 record.py <command> - <<'EOF'      (the JSON on standard input: safe with «'» in it)

Same shape as dates.py: «ok», «ask» or «refuse». Nothing here reads or writes Notion: the AI reads
and writes; this script only compares what the AI hands it — the text as the paper or the user wrote
it, never retyped.

Commands:
  parse      {"text", "locale"?: "dot"|"comma", "currency"?}
             a number as written: «1 249,90 ₪», «1,234.56», «-12»; «currency» settles «$» or «¥»;
             its «value» and «currency» are what money.py takes
  date       {"text"?, "time"?}
             a date as written («3 апреля 2026», «10.12.2026») to ISO, a time («7:30 pm») to 24 hours —
             what dates.py takes; «12/01/2026» and «7:30» alone are asked
  before     {"source", "planned": {...}, "locale"?}
             the paper's line — its text, or its fields as written — against what is about to be written
  after      {"confirmed": {...}, "read_back": {...}}
             what the user gave or agreed to against the record as read again after the write;
             «read_back» is the record as read again, never the values the AI meant to send
  duplicate  {"candidate": {...}, "existing": [{...}], "keys"?: [...]}
             rows that may be the same record: a question to the user, never a merge

Reading a number. One separator and three digits after it («1,234», «1.234») is thousands or a
decimal — «ask», unless the locale is given. Thousands are grouped by three: «1,23,456» is asked.
A space or «'» groups thousands only. Brackets around a number, a minus anywhere but in front, digits
of another script — «ask». The same currency sign twice — «refuse». A sign several currencies use —
«$», «¥» — gives no currency on its own: the answer names the sign and its currencies, and a
comparison asks when one of them is on the other side; «US$», «C$», «A$» and the like are read as
written. A three-letter word is a currency only if it is an ISO 4217 code: «VAT 17» is no amount.

Comparing. «10,00» and «10.00» are the same number; «₪», «NIS» and «ILS» the same currency; «кг» and
«kg» the same unit; «10.12.2026» (day first, as dots are written) and «2026-12-10» the same date, while
«12/01/2026» is asked. A number with a leading zero or dashes between digits — an ID, a phone, an
account, a policy — is compared sign by sign, letters too, never as a quantity: «012345678» is not
«12345678», «POL-2024-001» is not «INV-2024-001». «9:30» and «09:30» are the same time. A word that only
looks like a month («Mayo Clinic 12») is read as a date only in a date field. A field
missing from the other side, or a currency known on one side only, is «not checked», never «matched».
A duplicate is a row the same in every key — by default the source, the amount, the date and the
currency; a new row without one of them is «not checked».
"""
from __future__ import annotations

import re
import sys
import unicodedata
from decimal import Decimal, InvalidOperation
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dates  # noqa: E402
import money  # noqa: E402

Answer, refuse, ask, need = dates.Answer, dates.refuse, dates.ask, dates.need
# signs of one currency each; the longer ones are looked for first, so «US$» is never read as «$»
SYMBOLS = {"₪": "ILS", 'ש"ח': "ILS", "ש״ח": "ILS", "€": "EUR", "£": "GBP", "₽": "RUB", "₴": "UAH",
           "zł": "PLN", "US$": "USD", "C$": "CAD", "CA$": "CAD", "A$": "AUD", "AU$": "AUD", "NZ$": "NZD",
           "HK$": "HKD", "S$": "SGD", "R$": "BRL", "MX$": "MXN", "CN¥": "CNY", "JP¥": "JPY"}
# a currency as a base or a paper writes it in words — stems, any case ending; «доллар» is a shared sign
WORDS = [("шекел", "ILS"), ("шек", "ILS"), ("שקל", "ILS"), ("ש״ח", "ILS"), ("shekel", "ILS"), ("евро", "EUR"),
         ("euro", "EUR"), ("рубл", "RUB"), ("гривн", "UAH"), ("злот", "PLN"), ("фунт", "GBP"), ("pound", "GBP"),
         ("иен", "JPY"), ("йен", "JPY"), ("yen", "JPY"), ("юан", "CNY"), ("yuan", "CNY"), ("доллар", "$"),
         ("dollar", "$"), ("דולר", "$"), ("יורו", "EUR")]
# signs several currencies share: never one of them on a guess
SHARED = {"$": ["USD", "CAD", "AUD", "NZD", "HKD", "SGD", "MXN"], "¥": ["JPY", "CNY"]}
SPACES = {" ", " ", " ", " ", "'"}
# units as people write them, in Russian and Hebrew too; «мкг» is a microgram, never a milligram
UNITS = {"kg": "kg", "кг": "kg", 'ק"ג': "kg", "ק״ג": "kg", "g": "g", "gr": "g", "г": "g", "гр": "g",
         "גרם": "g", "mg": "mg", "мг": "mg", 'מ"ג': "mg", "מ״ג": "mg", "mcg": "mcg", "µg": "mcg",
         "μg": "mcg", "мкг": "mcg", "ml": "ml", "мл": "ml", 'מ"ל': "ml", "מ״ל": "ml", "l": "l", "л": "l",
         "ליטר": "l", "pcs": "pcs", "шт": "pcs"}
AMOUNT_KEYS = ("value", "amount", "sum", "total", "price")
ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ISO_MOMENT = re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}")
DOT_DATE = re.compile(r"^(\d{1,2})\.(\d{1,2})\.(\d{4})$")
SLASH_DATE = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$")
# month names as papers write them — English, Russian (any case ending), Hebrew; the longer stems first,
# so «мар» (March) is never read as «ма…» (May)
MONTHS = [("january", 1), ("february", 2), ("march", 3), ("april", 4), ("may", 5), ("june", 6), ("july", 7),
          ("august", 8), ("september", 9), ("october", 10), ("november", 11), ("december", 12),
          ("jan", 1), ("feb", 2), ("mar", 3), ("apr", 4), ("jun", 6), ("jul", 7), ("aug", 8), ("sept", 9),
          ("sep", 9), ("oct", 10), ("nov", 11), ("dec", 12),
          ("янв", 1), ("фев", 2), ("мар", 3), ("апр", 4), ("мая", 5), ("май", 5), ("июн", 6), ("июл", 7),
          ("авг", 8), ("сен", 9), ("окт", 10), ("ноя", 11), ("дек", 12),
          ("ינואר", 1), ("פברואר", 2), ("מרץ", 3), ("מרס", 3), ("אפריל", 4), ("מאי", 5), ("יוני", 6),
          ("יולי", 7), ("אוגוסט", 8), ("ספטמבר", 9), ("אוקטובר", 10), ("נובמבר", 11), ("דצמבר", 12)]
# a leading zero before a digit, or a dash between digits: an ID, a phone, an account — never a quantity
IDENTIFIER = re.compile(r"^\s*\+?0\d|\d\s?[-‐‑–]\s?\d")


def grouped(head: str, sep: str) -> bool:
    parts = head.split(sep)
    return 1 <= len(parts[0]) <= 3 and all(len(p) == 3 for p in parts[1:])


def parse_number(text, locale=None, currency_hint=None) -> dict:
    # a number as Notion gives it back (1249.9) is read as its shortest decimal form, never as a binary fraction
    if isinstance(text, bool) or not isinstance(text, (str, int, float)) or not str(text).strip():
        refuse("missing", field="text")
    t = unicodedata.normalize("NFKC", str(text)).strip()
    other = [c for c in t if c.isdigit() and c not in "0123456789"]
    if other:
        read = "".join(str(unicodedata.digit(c)) if c in other else c for c in t)
        ask("other_digits", text=text, read_as=read, hint="confirm the reading with the user")
    found = []
    for sym in sorted({**SYMBOLS, **dict.fromkeys(SHARED)}, key=len, reverse=True):
        n = t.count(sym)
        if n > 1:
            refuse("currency_twice", text=text)
        if n:
            found.append(sym)
            t = t.replace(sym, " ")
    for word in re.findall(r"\b([A-Z]{3})\b", t):
        code = money.ALIASES.get(word, word)
        if code in money.ISO and word in t:
            if t.count(word) > 1:
                refuse("currency_twice", text=text)
            found.append(code)
            t = t.replace(word, " ")
    codes = {SYMBOLS.get(f, f) for f in found if f not in SHARED}
    shared = sorted({f for f in found if f in SHARED})
    if len(codes) > 1 or len(shared) > 1 or (codes and shared and not codes <= set(SHARED[shared[0]])):
        ask("two_currencies", text=text)
    named = currency_code(currency_hint)
    if isinstance(named, list):
        named = None
    cur = next(iter(codes)) if codes else None
    extra = {}
    if shared and not cur:
        if named in SHARED[shared[0]]:
            cur = named
        else:
            extra = {"currency_sign": shared[0], "currency_options": SHARED[shared[0]]}
    if named and cur and named != cur:
        ask("currency_differs", text=text, written=cur, given=named)
    t = re.sub(r"\s+", " ", t.replace("−", "-")).strip()
    if t.startswith("(") or t.endswith(")"):
        ask("brackets_may_mean_minus", text=text, hint="accounts write a minus as brackets: ask which")
    neg = t.startswith("-")
    if neg:
        t = t[1:].strip()
    if "-" in t:
        ask("sign_unclear", text=text, hint="a minus after the number or inside it")
    if not t or not re.fullmatch(r"[\d.,' ]+", t):
        refuse("not_a_number", text=text)
    # a space or «'» groups thousands only: «1 249,90», «1'234.50» — never two numbers made one, «12 34»
    if re.search(r"[ ']", t) and not re.fullmatch(r"\d{1,3}([ ']\d{3})+([.,]\d+)?", t):
        refuse("separators_do_not_fit", text=text)
    for s in SPACES:
        t = t.replace(s, "")
    dots, commas = t.count("."), t.count(",")
    if dots and commas:
        dec = "." if t.rfind(".") > t.rfind(",") else ","
        head, _, tail = t.rpartition(dec)
        if dec in head or not tail or not head:
            refuse("separators_do_not_fit", text=text)
        if not grouped(head, "," if dec == "." else "."):
            ask("irregular_grouping", text=text, hint="thousands are grouped by three")
    elif dots + commas == 0:
        dec = None
    else:
        sep = "." if dots else ","
        last = t.rsplit(sep, 1)[1]
        if dots + commas > 1:
            if len(last) != 3:
                refuse("separators_do_not_fit", text=text)
            if not grouped(t, sep):
                ask("irregular_grouping", text=text, hint="thousands are grouped by three")
            dec = None
        elif len(last) == 3 and t.split(sep)[0] != "0":
            if locale not in ("dot", "comma"):
                ask("thousands_or_decimal", text=text,
                    options={"thousands": t.replace(sep, ""), "decimal": t.replace(sep, ".")})
            dec = sep if (sep == "." and locale == "dot") or (sep == "," and locale == "comma") else None
            if dec is None and not grouped(t, sep):
                ask("irregular_grouping", text=text, hint="thousands are grouped by three")
        else:
            dec = sep
    if dec:
        head, _, tail = t.rpartition(dec)
        body = head.replace(",", "").replace(".", "") + "." + tail
    else:
        body = t.replace(",", "").replace(".", "")
    if not re.fullmatch(r"\d*\.?\d+", body):
        refuse("not_a_number", text=text)
    try:
        value = Decimal(("-" if neg else "") + body)
    except InvalidOperation:
        refuse("not_a_number", text=text)
    return {"value": str(value), "currency": cur, **extra}


def currency_code(v):
    """The ISO code of a written currency, the list of a shared sign's currencies, or None."""
    if v in (None, ""):
        return None
    s = unicodedata.normalize("NFKC", str(v)).strip()
    if s in SHARED:
        return list(SHARED[s])
    if s in SYMBOLS:
        return SYMBOLS[s]
    up = money.ALIASES.get(s.upper(), s.upper())
    if up in money.ISO:
        return up
    low = s.casefold()
    for stem, code in WORDS:
        if low.startswith(stem):
            return list(SHARED[code]) if code in SHARED else code
    refuse("unknown_currency", value=v)


def c_parse(d):
    return parse_number(need(d, "text"), d.get("locale"), d.get("currency"))


def c_date(d):
    """A date as written — «10.12.2026», «3 апреля 2026», «April 3, 2026», «12/01/2026» (asked) — to ISO,
    for dates.py; a time as written — «19:30», «7:30 pm» — to 24 hours; «7:30» alone is dates.py's question."""
    out = {}
    if d.get("text") not in (None, ""):
        iso = as_date(need(d, "text"))
        if not iso:
            refuse("not_a_date", text=d["text"])
        out["date"] = iso
    if d.get("time") not in (None, ""):
        t = as_time(d["time"])
        if not t or (not re.search(r"[ap]\.?m", str(d["time"]), re.I) and not re.match(r"^\d{2}:", text(d["time"]))):
            ask("which_half_of_day", value=d["time"]) if t else refuse("not_a_time", time=d["time"])
        out["time"] = t
    if not out:
        refuse("missing", field="text")
    return out


# ---- comparing one field --------------------------------------------------------------------------

MATCH, DIFFERS, UNCHECKED = "matched", "differs", "not_checked"


def text(v) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", str(v)).strip())


def as_date(v):
    """The ISO date of a date as written, None if it is no date; «ask» when day and month may swap."""
    s = text(v)
    if ISO_DATE.match(s):
        return dates.date(s, "date").isoformat()
    m = DOT_DATE.match(s)
    if m:                                  # dots are written day first
        d, mo, y = (int(x) for x in m.groups())
        return dates.date(f"{y:04d}-{mo:02d}-{d:02d}", "date").isoformat()
    m = SLASH_DATE.match(s)
    if m:
        a, b, y = (int(x) for x in m.groups())
        if a <= 12 and b <= 12 and a != b:
            ask("day_or_month_first", value=s,
                options={"day_first": f"{y:04d}-{b:02d}-{a:02d}", "month_first": f"{y:04d}-{a:02d}-{b:02d}"})
        d, mo = (b, a) if b > 12 else (a, b)
        return dates.date(f"{y:04d}-{mo:02d}-{d:02d}", "date").isoformat()
    return worded_date(s)


def month_of(word: str):
    w = word.casefold().strip(".,")
    if w[:1] in ("ב", "ל") and len(w) > 3:          # Hebrew «באפריל», «לאפריל»: the prefix, then the month
        w = w[1:]
    if not w.isalpha():
        return None
    for stem, n in MONTHS:
        if w == stem:
            return n
        # a Russian month with its ending («марта», «сентября»): the stem and at most five letters more —
        # «маркировки» is no March; an English one up to its full name; a Hebrew one only whole
        if len(stem) >= 3 and w.startswith(stem) and (
                (stem.isascii() and len(w) <= len("september")) or
                (re.match(r"[а-яё]", stem) and len(w) <= len(stem) + 5)):
            return n
    return None


def worded_date(s: str):
    """«3 апр 2026», «3 April 2026», «April 3, 2026», «3 באפריל 2026» → ISO; a date in words without a year,
    or words it cannot read, is «ask», never a text compared letter by letter."""
    if not re.search(r"[^\W\d_]", s) or not re.search(r"\d", s):
        return None
    tokens = [t for t in re.split(r"[\s,]+", s.replace("г.", " ").replace("года", " ")) if t]
    nums = [t for t in tokens if t.isdigit()]
    words = [t for t in tokens if not t.isdigit()]
    months = [m for m in (month_of(w) for w in words) if m]
    if len(months) != 1:
        return None
    years = [int(t) for t in nums if len(t) == 4]
    days = [int(t) for t in nums if len(t) <= 2]
    if len(years) != 1 or len(days) != 1:
        ask("date_in_words_not_whole", value=s, hint="a day, a month and a year are needed")
    return dates.date(f"{years[0]:04d}-{months[0]:02d}-{days[0]:02d}", "date").isoformat()


def numeric_date(v):
    """A date written in digits only (ISO, dots, slashes) — never words — for a field not named as a date."""
    s = text(v)
    if ISO_DATE.match(s) or DOT_DATE.match(s) or SLASH_DATE.match(s):
        return as_date(s)
    return None


def as_date_or_none(v):
    try:
        return as_date(v)
    except Answer:
        return None


def digits(v) -> str:
    return re.sub(r"\D", "", text(v))


def ident(v) -> str:
    """An ID, a phone, a policy or a plate as compared: every letter and digit, case aside; only spaces and
    dashes dropped — «POL-2024-001» is never «INV-2024-001», «012» never «12», «2.5» never «25»."""
    return re.sub(r"[\s\-‐‑–]", "", text(v)).casefold()


def is_ident(v) -> bool:
    return bool(IDENTIFIER.search(text(v)))


def tokens(v) -> list:
    """A text with numbers in it, as compared: words case aside, each number by its value where it reads one
    way («13,5» is 13.5), else as written — «2.5 mg» is never «25 mg», «1/2» never «12»."""
    out = []
    for t in re.findall(r"\d[\d.,]*\d|\d|[^\d\s]+", text(v)):
        if t[0].isdigit():
            try:
                out.append(Decimal(parse_number(t)["value"]))
                continue
            except Answer:
                pass
        out.append(t.casefold())
    return out


def currencies(a, b) -> str:
    """Two written currencies: matched, differs, or «ask» when a shared sign may be the other one."""
    try:
        x, y = currency_code(a), currency_code(b)
    except Answer:
        return UNCHECKED                   # a currency this script cannot read: the field is not checked, never refused whole
    if isinstance(x, list) and isinstance(y, list):
        return MATCH if x == y else DIFFERS
    if isinstance(x, list) or isinstance(y, list):
        opts, code = (x, y) if isinstance(x, list) else (y, x)
        if code in opts:
            ask("which_currency", options=opts, other=code)
        return DIFFERS
    return MATCH if x == y else DIFFERS


def readings(v) -> list[dict]:
    try:
        return [parse_number(v)]
    except Answer as e:
        if e.body.get("ask") != "thousands_or_decimal":
            raise
        return [parse_number(v, loc) for loc in ("dot", "comma")]


def amounts(a, b, cur_a=None, cur_b=None) -> str:
    """Two amounts as written, each with the currency in its text or else beside it."""
    if is_ident(a) or is_ident(b):
        return MATCH if ident(a) and ident(a) == ident(b) else DIFFERS
    ra, rb = readings(a), readings(b)
    hits = [(x, y) for x in ra for y in rb if Decimal(x["value"]) == Decimal(y["value"])]
    if not hits:
        return DIFFERS                     # no reading of either side gives the other side's number
    if len(ra) * len(rb) > 1:
        ask("thousands_or_decimal", values=[text(a), text(b)], hint="one reading matches, the other does not")
    x, y = hits[0]
    ca = x["currency"] or x.get("currency_sign") or cur_a
    cb = y["currency"] or y.get("currency_sign") or cur_b
    if ca in (None, "") and cb in (None, ""):
        return MATCH
    if ca in (None, "") or cb in (None, ""):
        return UNCHECKED                   # a currency on one side only: the number agrees, the currency is not known
    return currencies(ca, cb)


DATE_FIELD = re.compile(r"date|due|day|until|issued|added|revisit|check|when|дата|תאריך", re.I)
TIME_RE = re.compile(r"^(\d{1,2}):(\d{2})(?::\d{2})?\s*([ap]\.?m\.?)?$", re.I)


def as_time(v):
    m = TIME_RE.match(text(v))
    if not m:
        return None
    h, mi, half = int(m.group(1)), int(m.group(2)), (m.group(3) or "").replace(".", "").lower()
    if half:
        if not 1 <= h <= 12:
            return None
        h = h % 12 + (12 if half == "pm" else 0)
    return f"{h:02d}:{mi:02d}" if h <= 23 and mi <= 59 else None


def half_of_day_open(v) -> bool:
    """«7:30» — an hour from 1 to 12 with no leading zero and no am or pm: morning or evening is not said."""
    m = TIME_RE.match(text(v))
    return bool(m) and not m.group(3) and not m.group(1).startswith("0") and 1 <= int(m.group(1)) <= 12


def same(field: str, a, b, cur_a=None, cur_b=None) -> str:
    if field in AMOUNT_KEYS:
        return amounts(a, b, cur_a, cur_b)
    if field == "currency":
        return currencies(a, b)
    if field == "unit":
        ua, ub = (UNITS.get(text(v).casefold().rstrip("."), text(v).casefold().rstrip(".")) for v in (a, b))
        return MATCH if ua == ub else DIFFERS
    if text(a) == text(b):
        return MATCH
    ta, tb = as_time(a), as_time(b)
    if ta and tb:
        if ta != tb:
            return DIFFERS
        if half_of_day_open(a) or half_of_day_open(b):
            # «7:30» against «07:30»: the same only if morning was meant — asked, never «matched»
            ask("which_half_of_day", values=[text(a), text(b)])
        return MATCH                                   # «19:30» is «7:30 pm», «09:30» is «9:30 am»
    datey = bool(DATE_FIELD.search(field))
    if datey or (numeric_date(a) and numeric_date(b)):
        if (ISO_MOMENT.match(text(a)) is None) != (ISO_MOMENT.match(text(b)) is None) and (as_date_or_none(a) or as_date_or_none(b)):
            return DIFFERS                 # a date and a moment with its hour are not the same value (Notion adds a time)
        da, db = (as_date(v) if datey else numeric_date(v) for v in (a, b))
        if da and db:
            return MATCH if da == db else DIFFERS
        if datey and (da or db) and re.search(r"\d", text(b if da else a)):
            # a date field: one side a date, the other with digits and not read as one — asked, never «differs»
            ask("date_not_read", value=text(b if da else a), other=da or db)
    if is_ident(a) or is_ident(b):
        return MATCH if ident(a) == ident(b) else DIFFERS
    if readings_ok(a) and readings_ok(b):
        return amounts(a, b, cur_a, cur_b)             # a number under the user's own column name, «Сумма»
    return MATCH if tokens(a) == tokens(b) else DIFFERS


def compare(expected: dict, got: dict) -> tuple[list, list, list]:
    matched, differs, unchecked = [], [], []
    for k, v in expected.items():
        if v in (None, ""):
            continue
        if k not in got or got[k] in (None, ""):
            unchecked.append(k)
            continue
        r = same(k, v, got[k], expected.get("currency"), got.get("currency"))
        if r == MATCH:
            matched.append(k)
        elif r == UNCHECKED:
            unchecked.append(k)
        else:
            differs.append({"field": k, "expected": v, "found": got[k]})
    return matched, differs, unchecked


def verdict(matched, differs, unchecked) -> str:
    if differs:
        return "differs"
    return "not_checked" if unchecked or not matched else "matched"


def c_before(d):
    src = need(d, "source")
    planned = need(d, "planned")
    if not isinstance(planned, dict) or not any(v not in (None, "") for v in planned.values()):
        refuse("missing", field="planned")
    if isinstance(src, dict):
        found = src
        # the paper's fields name an amount, or a currency, the record to be written lacks: asked, as for a line
        if any(src.get(k) not in (None, "") for k in AMOUNT_KEYS) and not any(k in planned for k in AMOUNT_KEYS):
            ask("amount_not_in_planned", paper=src, planned=planned)
        if src.get("currency") not in (None, "") and planned.get("currency") in (None, "") and not any(
                readings_have_currency(planned[k]) for k in AMOUNT_KEYS if k in planned):
            ask("currency_not_in_planned", paper=src, planned=planned)
    else:
        key = next((k for k in AMOUNT_KEYS if k in planned), None)
        if key:
            p = parse_number(src, d.get("locale"))
            found = {key: src}
            cur = p["currency"] or p.get("currency_sign")
            if cur:
                found["currency"] = cur
            # the paper names a currency and the record to be written has none: ask, never drop it
            if cur and planned.get("currency") in (None, "") and not readings_have_currency(planned[key]):
                ask("currency_not_in_planned", paper=src, planned=planned)
        elif readings_ok(src) and not as_date_or_none(src):
            # the paper's line is an amount and the record to be written holds none: ask, never compare past it
            ask("amount_not_in_planned", paper=src, planned=planned)
        elif len(planned) == 1:
            found = {next(iter(planned)): src}
        else:
            refuse("source_text_for_one_field_only", hint="give the paper's fields as written, as an object")
    matched, differs, unchecked = compare(planned, found)
    return {"result": verdict(matched, differs, unchecked), "matched": matched, "differs": differs,
            "not_in_source": unchecked, "show": {"source": src, "planned": planned}}


def readings_ok(v) -> bool:
    try:
        readings(v)
        return True
    except Answer:
        return False


def readings_have_currency(v) -> bool:
    try:
        return any(r["currency"] or r.get("currency_sign") for r in readings(v))
    except Answer:
        return False


def c_after(d):
    confirmed, back = need(d, "confirmed"), need(d, "read_back")
    if not isinstance(confirmed, dict) or not isinstance(back, dict):
        refuse("objects_needed")
    if not back:
        return {"result": "not_checked", "reason": "nothing_was_read_back"}
    matched, differs, unchecked = compare(confirmed, back)
    return {"result": verdict(matched, differs, unchecked), "matched": matched, "differs": differs,
            "not_checked": unchecked}


def c_duplicate(d):
    cand, rows = need(d, "candidate"), need(d, "existing")
    if not isinstance(cand, dict) or not isinstance(rows, list):
        refuse("objects_needed")
    if cand.get("id") not in (None, ""):
        keys = ["id"]
    elif d.get("keys"):
        keys = list(d["keys"])
    else:
        amount_key = next((k for k in AMOUNT_KEYS if k in cand), "amount")
        keys = ["source", amount_key, "date", "currency"]
    missing = [k for k in keys if cand.get(k) in (None, "")]
    if missing:
        return {"result": "not_checked", "missing": missing,
                "note": "the new row lacks what a duplicate is judged by: say so; nothing is asked on a guess"}
    hits, not_compared = [], []
    for i, r in enumerate(rows):
        if not isinstance(r, dict):
            continue
        if any(r.get(k) in (None, "") for k in keys):
            not_compared.append(i)
            continue
        if all(text(cand[k]).casefold() == text(r[k]).casefold()
               or same(k, cand[k], r[k], cand.get("currency"), r.get("currency")) == MATCH for k in keys):
            hits.append({"index": i, "same": keys})
    return {"result": "possible_duplicate" if hits else "no_duplicate_found", "rows": hits, "keys": keys,
            "not_compared": not_compared, "note": "ask the user; never merge or delete on this"}


COMMANDS = {"parse": c_parse, "date": c_date, "before": c_before, "after": c_after, "duplicate": c_duplicate}


def run(command: str, data) -> dict:
    if command not in COMMANDS:
        return {"status": "refuse", "reason": "unknown_command", "commands": sorted(COMMANDS)}
    if not isinstance(data, dict):
        return {"status": "refuse", "reason": "input_not_an_object"}
    try:
        return {"status": "ok", **COMMANDS[command](data)}
    except Answer as a:
        return a.body
    except InvalidOperation:
        return {"status": "refuse", "reason": "not_a_number"}


def main(argv=None) -> int:
    return dates.cli(argv, run, "record.py", sorted(COMMANDS))


if __name__ == "__main__":
    sys.exit(main())
