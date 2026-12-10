#!/usr/bin/env python3
"""Money for the user's AI, counted exactly, never guessed (Grafyla).

    python3 money.py <command> '<json>'
    python3 money.py <command> - <<'EOF'      (the JSON on standard input: safe with «'» in it)

Same shape as dates.py: one JSON object in, one out — «ok» with the result, «ask» with what the
user must settle, «refuse» with why it cannot be counted. Amounts are strings with a dot for the
decimal sign («1249.90») or whole numbers; a float is refused (it is not exact). Reading «1 249,90 ₪»
from a paper is record.py's `parse`. Every amount carries an ISO currency code; amounts of different
currencies are never added without a rate the user gives, with its date. VAT, tips and rates are
inputs, never known here. An amount with more digits than its currency has — «100.5 JPY» — is refused.
Where the exact result has more digits than the currency has, and no rounding was given and the
rules give different results, the answer is «ask»: rounding is the user's, or the shop's, rule. A unit
price is the one exception: it is rounded half up and given beside its exact value, for comparing.
A total of several currencies is «ask», with the total of each: one total needs a rate. Instalments
without the first date are «ask», with the payments: the dates are the user's.

Commands:
  sum          {"items": [{"amount", "currency"}]}                 the total (one currency) or each one
  split        {"amount", "currency", "parts"}                     shares that add up exactly
  yearly       {"amount", "currency", "per": "month"|"year"|"day"|"week", "one_time"?, "times_per_year"?}
  instalments  {"total", "currency", "count", "first_date"?, "every"?: {"months"|"weeks"|"days": n}}
  unit_price   {"price", "currency", "quantity", "unit", "per"?}    price per unit or per 100 g / 100 ml
  discount     {"price", "currency", "percent" | "off", "rounding"?}
  tax          {"amount", "currency", "rate_percent", "mode": "add"|"included", "rounding"?}
  convert      {"amount", "from", "to", "rate", "rate_date"}         rate: 1 from = rate to
Rounding: "half_up", "down" (toward zero) or "up" (away from zero). Shares and instalments put the extra
smallest units on the first ones, said in the answer («extra_units_first»).
A currency is an ISO 4217 code; «NIS» is read as ILS, any other code outside the list is refused, never
taken as a currency of its own. A percent, a discount, a tax rate and a rate are never negative.
Only the standard library; no network.
"""
from __future__ import annotations

import re
import sys
from decimal import ROUND_DOWN, ROUND_HALF_UP, ROUND_UP, Decimal, InvalidOperation
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dates  # noqa: E402

# the smallest unit of a currency, where it is not 2 digits (ISO 4217)
MINOR = {"BIF": 0, "CLP": 0, "DJF": 0, "GNF": 0, "ISK": 0, "JPY": 0, "KMF": 0, "KRW": 0, "PYG": 0, "RWF": 0,
         "UGX": 0, "VND": 0, "VUV": 0, "XAF": 0, "XOF": 0, "XPF": 0,
         "BHD": 3, "IQD": 3, "JOD": 3, "KWD": 3, "LYD": 3, "OMR": 3, "TND": 3}
CODE = re.compile(r"^[A-Z]{3}$")
# ISO 4217 codes in use (with the newest: XCG 2025, ZWG 2024, SLE, VED); a code outside them is refused,
# so «VAT», «SUM» or «PCS» on a receipt is never taken for a currency
ISO = frozenset("""
AED AFN ALL AMD ANG AOA ARS AUD AWG AZN BAM BBD BDT BGN BHD BIF BMD BND BOB BRL BSD BTN BWP BYN BZD
CAD CDF CHF CLP CNY COP CRC CUP CVE CZK DJF DKK DOP DZD EGP ERN ETB EUR FJD FKP GBP GEL GHS GIP GMD
GNF GTQ GYD HKD HNL HTG HUF IDR ILS INR IQD IRR ISK JMD JOD JPY KES KGS KHR KMF KPW KRW KWD KYD KZT
LAK LBP LKR LRD LSL LYD MAD MDL MGA MKD MMK MNT MOP MRU MUR MVR MWK MXN MYR MZN NAD NGN NIO NOK NPR
NZD OMR PAB PEN PGK PHP PKR PLN PYG QAR RON RSD RUB RWF SAR SBD SCR SDG SEK SGD SHP SLE SLL SOS SRD
SSP STN SVC SYP SZL THB TJS TMT TND TOP TRY TTD TWD TZS UAH UGX USD UYU UZS VED VES VND VUV WST XAF
XCD XCG XOF XPF YER ZAR ZMW ZWG ZWL
""".split())
ALIASES = {"NIS": "ILS"}  # the new Israeli shekel, as it is written in English in Israel
NUMBER = re.compile(r"^-?\d+(\.\d+)?$")
ROUNDING = {"half_up": ROUND_HALF_UP, "down": ROUND_DOWN, "up": ROUND_UP}
UNITS = {"g": ("mass", Decimal(1)), "kg": ("mass", Decimal(1000)), "ml": ("volume", Decimal(1)),
         "l": ("volume", Decimal(1000)), "pcs": ("count", Decimal(1))}

Answer, refuse, ask, need = dates.Answer, dates.refuse, dates.ask, dates.need


def amount(v, field="amount") -> Decimal:
    if isinstance(v, bool) or isinstance(v, float):
        refuse("not_exact_number", field=field, value=v, hint="give the amount as a string, «12.34»")
    if isinstance(v, int):
        return Decimal(v)
    if not isinstance(v, str) or not NUMBER.match(v.strip()):
        refuse("not_a_plain_number", field=field, value=v, hint="«1 249,90» is read by record.py parse")
    return Decimal(v.strip())


def currency(v, field="currency") -> str:
    v = v.strip().upper() if isinstance(v, str) else v        # «usd» is USD: a code has one meaning in any case
    if not isinstance(v, str) or not CODE.match(v):
        refuse("currency_code_needed", field=field, value=v)
    v = ALIASES.get(v, v)
    if v not in ISO:
        refuse("unknown_currency_code", field=field, value=v, hint="an ISO 4217 code, such as ILS, USD, EUR")
    return v


def cash(v, code: str, field="amount") -> Decimal:
    """An amount of money in its currency: no more digits than the currency has."""
    x = amount(v, field)
    if not fits(x, code):
        refuse("more_digits_than_the_currency_has", field=field, amount=str(x), currency=code)
    return x


def not_negative(x: Decimal, field: str) -> Decimal:
    if x < 0:
        refuse("must_not_be_negative", field=field, value=str(x))
    return x


def quantum(code: str) -> Decimal:
    return Decimal(1).scaleb(-MINOR.get(code, 2))


def fits(x: Decimal, code: str) -> bool:
    return x == x.quantize(quantum(code))


def rounded(x: Decimal, code: str, rule, what: str) -> tuple[str, bool]:
    if fits(x, code):
        return str(x.quantize(quantum(code))), False
    if rule is None:
        options = {k: str(x.quantize(quantum(code), r)) for k, r in ROUNDING.items()}
        if len(set(options.values())) == 1:      # every rule gives the same: nothing to ask
            return next(iter(options.values())), True
        ask("rounding", what=what, exact=str(x), options=options)
    if rule not in ROUNDING:
        refuse("unknown_rounding", value=rule, allowed=list(ROUNDING))
    return str(x.quantize(quantum(code), ROUNDING[rule])), True


def shares(total: Decimal, code: str, n: int) -> list[str]:
    if not fits(total, code):
        refuse("more_digits_than_the_currency_has", amount=str(total), currency=code)
    q = quantum(code)
    units = int((total / q).to_integral_value())
    sign = -1 if units < 0 else 1
    base, extra = divmod(abs(units), n)
    return [str((sign * (base + (1 if i < extra else 0)) * q).quantize(q)) for i in range(n)]


def whole(v, field, low=1, high=10000) -> int:
    if isinstance(v, bool) or not isinstance(v, int) or not low <= v <= high:
        refuse("whole_number_needed", field=field, value=v, low=low, high=high)
    return v


def c_sum(d):
    items = need(d, "items")
    if not isinstance(items, list) or not items:
        refuse("missing", field="items")
    totals: dict[str, Decimal] = {}
    for i, it in enumerate(items):
        if not isinstance(it, dict):
            refuse("not_an_object", field=f"items[{i}]")
        if not it.get("currency"):
            ask("currency_of_item", index=i, amount=it.get("amount"))
        code = currency(it["currency"], f"items[{i}].currency")
        totals[code] = totals.get(code, Decimal(0)) + cash(it.get("amount"), code, f"items[{i}].amount")
    out = {k: str(v.quantize(quantum(k))) for k, v in totals.items()}
    if len(out) > 1:
        # one total of several currencies needs a rate: each total is given, the one total is asked
        ask("currencies_differ", totals=out, count=len(items), hint="one total needs a rate and its date")
    (code, total), = out.items()
    return {"total": total, "currency": code, "totals": out, "count": len(items)}


def c_split(d):
    code = currency(need(d, "currency"))
    n = whole(need(d, "parts"), "parts", 1, 1000)
    parts = shares(amount(need(d, "amount")), code, n)
    return {"shares": parts, "currency": code, "check_sum": str(sum(Decimal(p) for p in parts)),
            "extra_units_first": len(set(parts)) > 1}


def c_yearly(d):
    code = currency(need(d, "currency"))
    x = cash(need(d, "amount"), code)
    per = need(d, "per")
    if per == "week" and "times_per_year" not in d:
        ask("weeks_in_a_year", options=[52, 53], hint="or give times_per_year")
    times = {"month": 12, "year": 1, "day": None, "week": None}
    if per not in times:
        refuse("unknown_period", value=per, allowed=list(times))
    if "times_per_year" in d:
        k = whole(d["times_per_year"], "times_per_year", 1, 366)
    elif per == "day":
        ask("days_in_a_year", options=[365, 366], hint="or give times_per_year")
    else:
        k = times[per]
    total = x * k
    once = cash(d["one_time"], code, "one_time") if d.get("one_time") not in (None, "") else Decimal(0)
    return {"per_year": str(total + once), "recurring": str(total), "one_time": str(once),
            "times_per_year": k, "currency": code}


def c_instalments(d):
    code = currency(need(d, "currency"))
    n = whole(need(d, "count"), "count", 1, 600)
    parts = shares(amount(need(d, "total"), "total"), code, n)
    out = {"payments": parts, "currency": code, "check_sum": str(sum(Decimal(p) for p in parts)),
           "extra_units_first": len(set(parts)) > 1}
    if not d.get("first_date"):
        # a plan of payments has dates: the first one and the step are the user's, never assumed
        ask("first_date_needed", hint="the date of the first payment, and the step if not monthly", **out)
    if d.get("first_date"):
        every = d.get("every") or {"months": 1}
        r = dates.run("recur", {"start": d["first_date"], "every": every, "count": n})
        if r["status"] != "ok":
            raise Answer(r.pop("status"), **r)
        out["dates"] = r["dates"]
        out["clamped_dates"] = r["clamped"]
        out["every"] = every
        out["every_given"] = bool(d.get("every"))     # a monthly step not given is said, never left silent
    return out


def c_unit_price(d):
    code = currency(need(d, "currency"))
    price, qty = cash(need(d, "price"), code, "price"), amount(need(d, "quantity"), "quantity")
    if qty <= 0:
        refuse("quantity_must_be_positive", value=str(qty))
    unit = need(d, "unit")
    if unit not in UNITS:
        refuse("unknown_unit", value=unit, allowed=list(UNITS))
    kind, factor = UNITS[unit]
    per = d.get("per") or {"mass": "100g", "volume": "100ml", "count": "1pcs"}[kind]
    m = re.match(r"^(\d+)(g|kg|ml|l|pcs)$", str(per))
    if not m:
        refuse("bad_per", value=per)
    pkind, pfactor = UNITS[m.group(2)]
    if pkind != kind:
        refuse("units_do_not_match", unit=unit, per=per)
    base = qty * factor
    per_base = Decimal(m.group(1)) * pfactor
    exact = price * per_base / base
    value, was = rounded(exact, code, d.get("rounding", "half_up"), "unit price")
    return {"price_per": per, "price": value, "exact": str(exact.normalize()), "rounded": was, "currency": code}


def c_discount(d):
    code = currency(need(d, "currency"))
    price = cash(need(d, "price"), code, "price")
    if ("percent" in d) == ("off" in d):
        refuse("give_percent_or_off")
    if price < 0:
        refuse("must_not_be_negative", field="price", value=str(price))
    off = (price * not_negative(amount(d["percent"], "percent"), "percent") / 100 if "percent" in d
           else not_negative(cash(d["off"], code, "off"), "off"))
    if off > price:
        refuse("discount_bigger_than_price", price=str(price), off=str(off))
    value, was = rounded(price - off, code, d.get("rounding"), "price after discount")
    return {"price_after": value, "saved": str(price - Decimal(value)), "rounded": was, "currency": code}


def c_tax(d):
    code = currency(need(d, "currency"))
    x, rate = cash(need(d, "amount"), code), not_negative(amount(need(d, "rate_percent"), "rate_percent"), "rate_percent")
    mode = need(d, "mode")
    if mode == "add":
        tax = x * rate / 100
        gross, _ = rounded(x + tax, code, d.get("rounding"), "amount with tax")
        return {"net": str(x), "tax": str(Decimal(gross) - x), "gross": gross, "currency": code}
    if mode == "included":
        net, _ = rounded(x * 100 / (100 + rate), code, d.get("rounding"), "amount without tax")
        return {"gross": str(x), "tax": str(x - Decimal(net)), "net": net, "currency": code}
    refuse("unknown_mode", value=mode, allowed=["add", "included"])


def c_convert(d):
    src, dst = currency(need(d, "from"), "from"), currency(need(d, "to"), "to")
    if "rate" not in d or d["rate"] in (None, ""):
        ask("rate_needed", hint="a rate the user gives or one checked from a source, with its date")
    if not d.get("rate_date"):
        ask("rate_date_needed")
    dates.date(d["rate_date"], "rate_date")
    rate = amount(d["rate"], "rate")
    if rate <= 0:
        refuse("rate_must_be_positive")
    value, was = rounded(cash(need(d, "amount"), src) * rate, dst, d.get("rounding"), "converted amount")
    return {"amount": value, "currency": dst, "rate": str(rate), "rate_date": d["rate_date"], "rounded": was}


COMMANDS = {"sum": c_sum, "split": c_split, "yearly": c_yearly, "instalments": c_instalments,
            "unit_price": c_unit_price, "discount": c_discount, "tax": c_tax, "convert": c_convert}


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
    return dates.cli(argv, run, "money.py", sorted(COMMANDS))


if __name__ == "__main__":
    sys.exit(main())
