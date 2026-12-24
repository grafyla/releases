#!/usr/bin/env python3
"""What to do with an affair the user speaks of: a record, an event, a reminder or one question
(Grafyla, docs/DESIGN_PHASE3.md §11; the rules it carries out — NOTION-14 «Write», CORE-3, CAL-1, HEALTH-8).

    python3 affair.py decide - <<'EOF'      before anything is written, set, offered or asked
    python3 affair.py check - <<'EOF'       after it, before the answer to the user

One JSON object in, one JSON object out, as dates.py says: «ok» with the result; «ask» — with what to find
out first, by your tool where it says so; «refuse» — with why; «rule» — the choice is yours, by the rule it names: a
calendar is connected, and an event of this affair stands in it or you could not see. The AI reads the message; the choice is made
here. One call for one affair: a message with two of them is two calls, and an answer still ends in one
question — the second waits for the answer to the first. No call: a note to keep — a thing to read, watch, buy or
try some day, a recipe, a recommendation, an idea, a link (NOTION-13) —, a medicine, a dose, an allergy or a fact
about the user to keep (NOTION-11), unless the user also asks to be reminded of it or not to forget it; an affair
called off, or put off with no new day (NOTION-14 «An affair that moved»).

decide — the fields, each from the user's message and your tools, never a guess; not known → null, and it says
where it cannot go on without one:
  what       the affair in a few of the user's words; one you are not sure of stays as the user wrote it, no guess at it
  words      a list: every thing, place and name in «what», each as {"word": letter for letter as it stands there, with what is written together with it, "may_be": a list}. Fill the
             list before you settle on a reading: every different thing the word names in its language of which this same
             message would hold, in two or three words each («wipe the mouse» → a computer's, an animal), the less usual
             one too; only one → that one, never an empty list. Kinds, parts, uses or places of one thing are one («a class», «a
             practice hour»), and so are two names of it; a sense that does not fit the message is none. ["?"] — you do not know the word, or what a name is the name of; a
             person's name is known as one, a typo as the word it stands for; what the user or the user's records say of it counts
  rest       a list: every other word of «what» — deeds, how, the small joining ones too
  told       a list: the words of «words», as they stand in it, that your answers in this chat, or an earlier run for this one, already say you do not know; else null
  asked      a list: everything the message holds, in any language —
               book        a place or an hour to be got from somebody else («book a table», «sign me up with the
                           tailor», «arrange it with the neighbour»)
               calendar    the calendar or an event, by name; a word that schedules («schedule», «set a meeting»)
               reminder    a reminder, by name («remind me», «set a reminder»)
               not_forget  not to forget it («don't let me forget», «keep it in mind for me», «see that I don't miss»)
               note        write it down, or Notion by name («write down», «note», «record»); not where the words of
                           writing only mean the reminder or the event («write me a reminder»)
               move        an affair already kept has a new day or hour: «date» and «time» are then what it has after
                           the move, the one the user did not change read from its record («none» — it has none);
                           «recorded» and «standing» are filled too, and «remind_at» where a reminder stands
               affair      none of these: «add», «create», «start», or the bare affair
  kind       errand — done at its hour where the user is (call, send, switch on); there — an errand at a place
             (pick up, bring, take to); visit — be somewhere at the hour others set (a doctor, a class, a
             meeting); deadline — to be done by that day (a payment, a renewal)
  home       health, in any language — of the body, never of a paper or a car: a test, a check, a scan, a mapping (moles),
             a vaccination, a visit to a doctor, a procedure; money — a sum, a payment, a debt, a subscription; documents —
             a paper's number, a phone, an address, an account; other — all else, a paper's term with no number in the message too
  days       a list: every day and hour the user's words name about this affair (a week, a month, «soon» is no day:
             it goes into the record's note), a day with its hour as one entry —
             {"words": as the user said it, "whose": affair, reminder, other or unclear, "of": for the last two, whose
             it is or may be instead}; none named → []
               affair      the day the affair itself is done, or the user is to be there
               reminder    when the user wants to be reminded, said apart from it («an hour before», «the evening before»)
               other       it cannot be that: the words tie it to a thing («the receipt of 5 May» → of: the receipt),
                           a birthday or a holiday has it by nature, or the affair's own day stands beside it
               unclear     the words bear both («wash the car for the wedding on 5 May»: the washing or the wedding?).
                           Do not choose, however likely one is: the user is asked
  date, time the affair's own day and hour, «YYYY-MM-DD» and «HH:MM» as dates.py and record.py read them, or null;
             of several days on end the first
  end        the last of several days on end, or the hour it ends at («from 8 to 12» → «12:00»); else null
  remind_at  «YYYY-MM-DDTHH:MM», the day alone where no hour is named: when the reminder is to come, where the user
             said it, counted from the affair's hour by dates.py if need be; else null; two reminders → two runs (second). For
             a move: the hour the user had chosen, counted again from the new one; you had proposed it → «none»
  repeat     true when it comes again every day, week or month
  recorded   yes when this affair has its record in Notion already: made earlier in the chat, or found and named by
             the user as the one («Is it this page?» comes first, alone); no — an event or a reminder alone is no
             record; declined when the user said no to it; null is no, but for a move: look for its record first
  calendar   yes, none or unknown — from the list of the user's calendars, never from memory; the list fails → yes
  reminders  yes or no — whether the user's part says your platform runs scheduled tasks
  tz         the user's time zone; guest — the trusted contact's name, or null
  line       keep, not_wanted or full — «Affairs» on the user's map; null is keep
  standing   for move, where recorded is yes, and where one was made earlier in the chat: the day and hour its reminder
             stands at now, in the user's time zone — with a calendar, the start of its event as you read it there —;
             none only where you looked and nothing of it stands; unknown when you could not see
  that_day,  with a calendar, before an event is made, two looks, each a list of titles with day and hour as your tool
  by_words   shows them, [] where it shows none, null where you did not look: the calendar on that day; and the calendar
             from today on, searched by the affair's words — it may stand on another day. It is among them → «standing»
  second     true when the user wants one more reminder beside the one that stands («and at nine too»), and for the
             second of two asked for in one message: its run comes when the first is set, never together; else null

The answer of decide: «now» — the steps, in their order; «question» — the one question that ends the answer,
or null, a reminder's with the hour to offer in «at», and in «places» other marks for it than {hour}, {day}; «then» — what follows each answer to it, in the same form or in words;
«say» — what the user is told; «never» — what this answer must not hold; «plan» — a line to hand to check.

check — «plan» as decide gave it, and what your tools showed, not what you meant to do:
  record, line      «read back», «not read back», «stood before» — before this answer — or none; line: «asked for» — by the user, beyond the plan, the page within its 20 lines
  title             the record's title as it reads in Notion now
  numbers           what a number in the title is when it is no day and no hour («58 — the sum»), or none
  reminder, event   the day and hour it stands at, in the user's time zone, «YYYY-MM-DDTHH:MM» (a day for a whole-day
                    event), «stood before», or none; an event's own reminder, set where the step gave «remind_at», is
                    «reminder» too; «not read back» — you tried, and could not see whether it is there
  question          what your answer will end with, in the plan's word, or none; it waits for another affair's
                    question → the plan's word all the same
  asks              where the plan names an hour to ask of: the question as the user will read it, with {hour} and {day} where that hour and
                    the number of its day stand («A reminder on {day} March at {hour}?») no digit of your own, and no
                    other hour in words («at noon», «in the evening»): check writes them in; it waits for another affair's question → «waits»
  tells             where the plan names a word you do not know: what your answer says of it, word for word as the user will read
                    it, the word letter for letter — one short phrase, twelve words at most beside it: not known, left as written; a reminder not seen → it too
  reading           where the plan names a word: where your reading of it, or its translation, stands in the title, the note, the
                    keywords, the line, a reminder or an event, as you read them back, or none
Its answer: «complete», with «holds» — the phrase your answer holds — and «end» — the question that ends it, both copied as they
stand; «missing» — do it now and run check again; only what your tool refused to do is told to the user as not done;
«unconfirmed» — you tried and cannot see it: do as it says and stop there, no second try and no
further check; «too_much» — what was not asked.
"""
from __future__ import annotations

import datetime as dt
import re
import sys
import unicodedata
from os.path import commonprefix
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dates  # noqa: E402

refuse, ask, need = dates.refuse, dates.ask, dates.need
# what the message holds, the first that is there decides (NOTION-14 «Write», (0) to (5))
ORDER = ("move", "book", "calendar", "not_forget", "reminder", "note", "affair")
KINDS = ("errand", "there", "visit", "deadline")
HOMES = ("health", "money", "documents", "other")
BEFORE = "stood before"
ASKED = "asked for"
WHOSE = ("affair", "reminder", "other", "unclear")
SHORT = 12                      # words of the answer on a word of the user's that is not known
WRITES = ("record", "change_record", "event", "reminder", "move_reminder")
AT_HOUR = ("decide again: «asked» — reminder, that day and hour in «remind_at», «recorded», «standing» and «told» as they are now")
EVENT_AGAIN = ("decide again: «asked» — calendar, and reminder where «remind_at» is there; the day and hour, «recorded», "
               "«standing» and «told» as they are now")
LOOK = ("read the calendar with your tool twice: that day → «that_day», and from today on by the affair's words → «by_words»: an "
        "event of this affair may stand there on another day, made in another chat too. It does → its start in «standing»; you "
        "could not read it → «standing»: unknown. An overlap is named (CAL-3)")
BY_RULE = {"status": "rule", "by": "NOTION-14 from «Write» to «Not to forget», CAL-1, CAL-3", "do": "an event of this affair stands in the "
           "calendar, or you could not see whether one does: the script does not choose here. Seen → read it first — its "
           "start, its own reminders, its guests —, then put right what stands: never the same event twice, no second "
           "invitation, an hour already past said and asked for again. Not seen → say so and make "
           "nothing before the user has said whether there is one. The record goes by its home's rule. No check after it"}
AGAIN = ("decide again: the same «asked», «days» as the user now says, the affair's own day and hour in «date» and "
         "«time», «recorded» yes if its record is made, «told» as it is now")
ANY = "any"
CANNOT = "say which old one still stands, its day and hour"
OWN_REMINDER = ("health", "money", "documents")  # homes whose own rule offers one for the date it writes
EVENING, MORNING = dt.time(20, 0), dt.time(9, 0)
EARLY = dt.time(11, 0)          # a visit before this hour is reminded of the evening before
LEAD = dt.timedelta(hours=2)    # a later one — so long before it
SAY = {
    "no_calendar": "no calendar is connected, so there is no event",
    "not_booked": "it is not booked or arranged with anyone: you have asked nobody",
    "record_silent": "the record itself reminds of nothing",
    "no_reminder_yet": "no reminder is set yet",
    "once_booked": "no reminder is set, because nobody has agreed to the hour yet: ask for one once it is booked",
    "moved": "the new day and hour of what stood at the old one",
    "stays": "what already stands for it stays where it is: its day and hour",
    "nothing_reminds": "nothing here can remind of it",
    "not_set": "no reminder is set, since no day or no hour was given",
    "still": "what stood at the old day and hour still stands there",
    "not_seen": "you could not see whether a reminder or an event of it stands already",
    "after_start": "the reminder is not set: an event's own reminder cannot come after the event has begun",
    "no_record": "no record of it is kept",
    "be_there": "the reminder comes at the very hour the user is to be there",
    "past": "the day or hour named is already past",
    "late": "the reminder comes after the affair's own hour",
    "reminder_past": "the reminder is not set: its hour is already past",
    "whole_day": "the event is for the whole day, no hour was named",
    "guest": "the event invites the trusted contact, by name",
    "no_link": "the record has no link on the settings page, and why",
    "repeat": "the record is one; it does not come again by itself",
}


def one_of(d: dict, key: str, allowed, default=None):
    v = d.get(key)
    if v in (None, "") and default is not None:
        return default
    if v not in allowed:
        refuse("unknown_value", field=key, value=v, allowed=list(allowed))
    return v


def numbers(text) -> set[int]:
    """Every number of a text, in any script: «16:30» is 16 and 30."""
    return {int(n) for n in re.findall(r"\d+", str(text or ""))}


def whose_days(d: dict) -> list[dict]:
    """The days the user named, each with whose it is; left out is not the same as none."""
    got = d.get("days")
    if got is None:
        refuse("missing", field="days")
    if not isinstance(got, list) or not all(isinstance(x, dict) for x in got):
        refuse("unknown_value", field="days", value=got, allowed=["a list of {words, whose, of}", []])
    for x in got:
        need(x, "words")
        if one_of(x, "whose", WHOSE) in ("other", "unclear"):
            x["of"] = str(need(x, "of"))
    return got


UNSEEN = re.compile("[\x00\u00ad\u061c\u200b\u200e\u200f\u202a-\u202e\u2060\u2066-\u2069\ufe0e\ufe0f\ufeff]")      # characters that show nothing
NO_SPACES = re.compile("[\u0e00-\u0eff\u1000-\u109f\u1780-\u17ff\u3005-\u3007\u3021-\u3029\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff\uff66-\uff9f"
                       "\U00020000-\U0003ffff]")                                                      # scripts written without spaces
PAIRS = set(("\u00ab\u00bb \u00bb\u00ab \u201c\u201d \u201e\u201c \u201e\u201d \u201d\u201d \u2018\u2019 \u201a\u2018 \u201a\u2019 \u2039\u203a "
             "\u300c\u300d \u300e\u300f \u300a\u300b \u3008\u3009 \u3010\u3011 () [] \"\" '' `` ** \u05f4\u05f4 \u05f3\u05f3").split())      # quotes, brackets, bold
STOPS = re.compile("COMMA|FULL STOP|SEMICOLON|COLON|QUESTION|EXCLAMATION|INTERROBANG|ELLIPSIS|DANDA|EM DASH|HORIZONTAL BAR")     # in a sign's
JOINS = ".'\"\u2019\u05f3\u05f4\u2013"         # its Unicode name; these end a word only where no letter follows: «Nova.com», «Nova's», «A\u2013B»


def plain(text) -> str:
    """A text as it is compared, everywhere: letter for letter and sign for sign. Only what the eye cannot see is let go — how much
    space stands between two words, an unseen character, the two ways a computer may keep one letter with an accent."""
    return " ".join(unicodedata.normalize("NFC", UNSEEN.sub("", str(text))).split())


def ends(sign: str, beyond: str, edge: str, before: bool = False) -> bool:
    """Whether a word ends at the sign written next to it: at a space, a bracket, a stop of the sentence. The one place that says so, for a name
    and for the count of words. Any other sign joins what stands on its two sides («C#», «AC/DC», «Nova-2»), one nobody thought of too, in any
    width. «beyond» is what stands past that sign, «edge» — the word's own last letter on that side."""
    sign, beyond, edge = (x if len(unicodedata.normalize("NFKC", x)) != 1 else unicodedata.normalize("NFKC", x) for x in (sign, beyond, edge))
    kind, past = unicodedata.category(sign), unicodedata.category(beyond)[0] in "LNMS"
    if not sign.strip():
        return True
    if kind[0] in "LN":
        return bool(NO_SPACES.search(sign + edge))                    # in a script without spaces the next letter begins the next word
    if sign in JOINS:
        return not past and not (before and sign == ".")               # «.NET» is no «NET»
    if sign in ",:" and beyond.isdigit() and edge.isdigit():
        return False                                                   # «10:30» is one, «Nova, Hush» two
    return kind in ("Ps", "Pe", "Pi", "Pf") or kind[0] == "P" and bool(STOPS.search(unicodedata.name(sign, "")))


def stands_at(name: str, text: str) -> list[tuple[int, int]]:
    """Every place where a name stands in a text as it is written and whole: between the two marks of a pair, or ended on both sides."""
    out, at, wide = [], text.find(name) if name else -1, "  " + text + "  "
    while at >= 0:
        end = at + len(name)
        two, left, right, after = wide[at], wide[at + 1], wide[end + 2], wide[end + 3]
        if left + right in PAIRS or ends(left, two, name[0], True) and ends(right, after, name[-1]):
            out.append((at, end))
        at = text.find(name, at + 1)
    return out


def places(names: list[str], text: str) -> list | None:
    """A place for each name, none over another: «Red Barn» is no place of «Barn». None: they do not all stand there."""
    names = sorted(names, key=lambda n: (-len(n), n))

    def rest(i, taken):
        if i == len(names):
            return taken
        after = taken[-1][0] if i and names[i] == names[i - 1] else -1           # the same name twice: one after the other
        tries = (rest(i + 1, taken + [(at, end)]) for at, end in stands_at(names[i], text)
                 if at > after and all(end <= a or b <= at for a, b in taken))
        return next((t for t in tries if t is not None), None)
    return rest(0, [])


def absent(names: list[str], text: str) -> list[str]:
    """The names with no place of their own in a text."""
    there, out = [], []
    for n in sorted(names, key=len, reverse=True):
        (out if places(there + [n], text) is None else there).append(n)
    return out


def without(names: list[str], text: str) -> str:
    """A text with each name that stands in it taken out once."""
    there = [n for n in names if stands_at(n, text)]
    while places(there, text) is None:
        there.remove(absent(there, text)[0])
    for at, end in sorted(places(there, text), reverse=True):
        text = text[:at] + " " + text[end:]
    return text


def length(text: str) -> int:
    """How many words a person reads, each ended as `ends` says; in a script without spaces, about one for two letters: no exact count."""
    wide, apart = " " + text + " ", ""
    for i, c in enumerate(text, 1):
        apart += " " if not c.isalnum() and ends(c, wide[i + 1], wide[i - 1]) else c
    return sum(any(c.isalnum() for c in NO_SPACES.sub("", w)) for w in apart.split()) + sum(c.isalpha() for c in NO_SPACES.findall(text)) // 2


def packed(names: list[str]) -> str:
    """Names as one word of the plan line, nothing of them lost: unpacked gives back the same."""
    return "|".join(n.replace("%", "%25").replace("_", "%5F").replace("|", "%7C").replace(" ", "_") for n in names)


def unpacked(word: str) -> list[str]:
    return [n.replace("_", " ").replace("%7C", "|").replace("%5F", "_").replace("%25", "%") for n in word.split("|")]


def runs(text: str) -> list[str]:
    """The words of a text: letters and digits one after another, with the vowels some scripts write as marks, a Korean syllable in its letters."""
    text = "".join(unicodedata.normalize("NFD", c) if "\uac00" <= c <= "\ud7a3" else c for c in unicodedata.normalize("NFC", text.casefold()))
    return "".join(c if c.isalnum() or unicodedata.category(c)[0] == "M" else " " for c in text).split()


def alike(word: str, text: str) -> bool:
    """Whether a word is named in a text, in another form too: a case, a plural, a letter put before it. Only for the question
    whether the AI left a word of «what» out; what the user wrote is never compared by it."""
    for t in runs(text):
        for w in runs(word):
            least = min(len(w), len(t))
            if w == t or (least >= 3 and (w in t or t in w or len(commonprefix([w, t])) >= max(3, least - 2))):
                return True
    return False


def left_out(what: str, given: list[str], when: str) -> list[str]:
    """The words of «what», of three letters or more, that the AI named neither as a thing nor among the rest. In a script without
    spaces a whole sentence is one run: each word named takes its own place out of it, and three letters that stay together are a word."""
    out, named = [], sorted([w for g in given for w in runs(g)], key=len, reverse=True)
    stock = named + runs(when)                   # each is used up where it stands once
    for t in runs(what):
        if NO_SPACES.search(t):
            for w in stock[:]:
                if w in t:
                    t = t.replace(w, " ", 1)
                    stock.remove(w)
            out += [x for x in t.split() if sum(c.isalpha() for c in x) >= 3]
        elif len(re.sub(r"\d", "", t)) >= 3 and not any(t in w for w in runs(when)) and not any(alike(w, t) for w in named):
            out.append(t)
    return [unicodedata.normalize("NFC", x) for x in out]


def words_of(d: dict) -> list[dict]:
    """The words the AI does not know («?») or that read two ways in this very message: they stand in the record as the user wrote
    them. The AI lists what each word may be; which of them these are is worked out from that, since an AI sure of the wrong
    reading would name no doubt (memory-files #2571). Only of a word not known is the user told."""
    got = d.get("words")
    if got is None:
        ask("words", do="every thing, place and name in «what», with what it may be here, as the first lines say; the other words → «rest»")
    if not isinstance(got, list) or not all(isinstance(x, dict) for x in got):
        refuse("unknown_value", field="words", value=got, allowed=["a list of {word, may_be}"])
    for x in got:
        need(x, "word")
        if not isinstance(x.get("may_be"), list) or not x["may_be"]:
            ask("words", found=[x["word"]], do="«may_be» is a list: every thing it may be in this message; not known → [\"?\"]")
    when = " ".join(str(x.get("words")) for x in d.get("days") or [] if isinstance(x, dict))        # a month's name is no thing
    left = left_out(plain(d["what"]), [str(x["word"]) for x in got] + [str(d.get("rest") or "")], when)
    if left:
        ask("words", found=left, do="these stand in «what», not in «words» or «rest»: a thing, a place or a name → «words», with "
                                    "what it may be here; a deed, a time or a joining word → «rest»")
    odd = [{"word": plain(x["word"]), "known": str(x["may_be"][0]).strip() not in ("?", "")} for x in got
           if len(x["may_be"]) > 1 or str(x["may_be"][0]).strip() in ("?", "")]
    lost = [x["word"] for x in odd if not x["word"]] or absent([x["word"] for x in odd], plain(d["what"]))
    if lost:                            # so the user's own words are always a title that passes
        ask("words", found=lost, do="each stands in «words» as it stands in «what», letter for letter, with all that is written together "
                                    "with it (a letter before it, «'s», «-2»), quotes aside, and each has a place of its own there: «what» in the user's own words")
    return odd


def places_for(what: str) -> int:
    """How many braces mark the places of the day and the hour in a question: one more than the affair's own words have around such a word, so
    that a place is never taken for a name, nor a name for a place."""
    n = 1
    while "{" * n + "hour" + "}" * n in what or "{" * n + "day" + "}" * n in what:
        n += 1
    return n


def filled(asks: str, plan: str, names: list[str]) -> str | None:
    """The question with the plan's day and hour written in. The AI leaves the places for them and writes no digit of its own, so no
    other hour can be offered; to read one out of a sentence in any language failed twice (memory-engine #136). A number or a brace in a
    name kept as written is the name's."""
    at, n = plan.rstrip("{"), 1 + plan.count("{")
    hour, day = ("{" * n + x + "}" * n for x in ("hour", "day"))
    asks = plain(asks)
    end = asks.replace(hour, at[11:16]).replace(day, str(int(at[8:10])))
    rest = without(names, asks.replace(hour, " ").replace(day, " "))
    return None if hour not in asks or re.search(r"[\d{}]", rest) else end


ABROAD = re.compile(r"T\d\d:\d\d\S*?(Z|[+-]\d\d:?\d\d)$")          # an hour with its offset from UTC


def day_and_hour(d: dict, key: str) -> tuple[dt.date | None, dt.time | None]:
    v = d.get(key)
    if isinstance(v, str) and ABROAD.search(v.strip()):
        try:
            x = dt.datetime.fromisoformat(v.strip()).astimezone(dates.zone(need(d, "tz")))
        except ValueError:
            refuse("unknown_value", field=key, value=v, allowed=["YYYY-MM-DDTHH:MM", "YYYY-MM-DD", "none"])
        return x.date(), x.time().replace(second=0, microsecond=0)
    if v in (None, "", "none", "unknown"):
        return None, None
    found = re.fullmatch(r"(\d{4}-\d\d-\d\d)(?:[T ](\d\d:\d\d)(?::\d\d.*)?)?", str(v).strip())
    if not found:
        refuse("unknown_value", field=key, value=v, allowed=["YYYY-MM-DDTHH:MM", "YYYY-MM-DD", "none"])
    return dates.date(found[1]), dates.time(found[2]) if found[2] else None


def moment(day: dt.date, at: dt.time | None) -> str:
    return "%sT%s" % (day.isoformat(), at.strftime("%H:%M")) if at else day.isoformat()


class Affair:
    def __init__(self, d: dict):
        need(d, "what")
        self.words = words_of(d)
        asked = need(d, "asked")
        asked = [asked] if isinstance(asked, str) else asked
        if not isinstance(asked, list) or not asked:
            refuse("unknown_value", field="asked", value=asked, allowed=list(ORDER))
        for a in asked:
            if a not in ORDER:
                refuse("unknown_value", field="asked", value=a, allowed=list(ORDER))
        self.asked = next(a for a in ORDER if a in asked)
        self.also = set(asked) - {self.asked}
        self.planned = self.asked == "book"
        self.kind = one_of(d, "kind", KINDS)
        self.home = one_of(d, "home", HOMES)
        given = {k: None if d.get(k) == "none" else d.get(k) for k in ("date", "time")}
        self.day = dates.date(given["date"]) if given["date"] else None
        self.at = dates.time(given["time"]) if given["time"] else None
        for k, v in (("date", self.day), ("time", self.at)):
            if self.asked == "move" and v is None and d.get(k) != "none" and (self.day or self.at):
                ask(k, do="the user moved the other one: what this affair's record or its event has here stands — read it "
                          "there and decide again with it; it has none → «none»")
        self.recorded = one_of(d, "recorded", ("yes", "no", "declined"), "no")
        if self.asked == "move" and d.get("recorded") in (None, ""):
            ask("recorded", do="was a record of it made in this chat? else search Notion for it once (NOTION-14): there is one "
                               "→ «yes»; none, only an event or a reminder → «no»")
        self.unrecorded = self.asked == "move" and self.recorded != "yes"
        self.declined, self.recorded = self.recorded == "declined" and "note" not in asked, self.recorded == "yes"
        named = whose_days(d)
        own = [x for x in named if x["whose"] == "affair"]
        self.others = [x for x in named if x["whose"] == "other"]
        self.unclear = [x for x in named if x["whose"] == "unclear"]
        self.own = own
        self.end = self.until = None
        if d.get("end") not in (None, "none"):
            if re.fullmatch(r"\d\d?:\d\d", str(d["end"])):
                self.until = dates.time(d["end"])
            else:
                self.end = day_and_hour(d, "end")[0]
        self.remind = day_and_hour(d, "remind_at")          # the reminder's own day and hour, said apart from the affair's
        self.hour_is_affairs = d.get("remind_at") == "none"
        if sum(x["whose"] == "reminder" for x in named) > 1:
            ask("days", do="two reminders → a run and a check for each, with that one alone in «days» and «remind_at»; in the "
                           "second «recorded» and «standing» as they are after the first, and «second» true")
        if any(x["whose"] == "reminder" for x in named) and not self.remind[0]:
            ask("remind_at", do="the user said when to be reminded: count that day and hour and put them here")
        if self.remind[0] and not {"reminder", "not_forget", "move"} & set(asked):
            ask("asked", do="«remind_at» is there, so the user asked to be reminded: «reminder» is in «asked» too; the user "
                            "did not → empty «remind_at»")
        self.settle(d, own)
        self.repeat = d.get("repeat") not in (None, False, "no", "none", "false")
        self.calendar = one_of(d, "calendar", ("yes", "none", "unknown"), "unknown")
        self.reminders = one_of(d, "reminders", ("yes", "no"))
        self.line = one_of(d, "line", ("keep", "not_wanted", "full"), "keep")
        self.guest = None if d.get("guest") == "none" else d.get("guest")
        self.standing = d.get("standing")
        if self.standing == "other":       # what stands at the hour is another affair's
            d = {**d, "standing": "none"}
        self.seen = {k: d.get(k) for k in ("that_day", "by_words")}
        self.stood = moment(*x) if (x := day_and_hour(d, "standing"))[0] else None
        self.second = d.get("second") not in (None, False, "no", "none", "false")
        if self.second:
            stands(self)                  # beside what? «none» there: this one is the first
            self.second = bool(self.stood)
        z = dates.zone(need(d, "tz"))
        try:
            clock = dt.datetime.fromisoformat(d["now"]) if d.get("now") else dt.datetime.now(z)
        except (TypeError, ValueError):
            refuse("unknown_value", field="now", value=d["now"], allowed=["left out", "YYYY-MM-DDTHH:MM"])
        self.now = (clock.astimezone(z) if clock.tzinfo else clock).replace(tzinfo=None, second=0, microsecond=0)

    def settle(self, d: dict, own: list):
        """The fields against the user's words: a day lost on the way, or made up, goes back to the AI."""
        given = self.day or self.at
        if self.unclear and own:
            ask("days", do="the affair has a day of its own, so no other is «unclear»: say whose that one is; a day and "
                           "its hour are one entry")
        if self.unclear:
            self.day = self.at = None    # whichever reading the AI took, the user is asked
            return
        if given and not own and not self.recorded and self.asked != "move" and d.get("standing") in (None, ""):
            ask("days", do="«date» or «time» holds what no words of the user give this affair: add those words to "
                           "«days», or empty the field; said earlier in the chat → look for what was made for it, its day and "
                           "hour in «standing», «none» where nothing was")
        if own and not given:
            ask("date", do="the user named the affair's day or hour: put it in «date» and «time»; a week, a month, "
                           "«soon» is no day → out of «days», into the record's note")
        left = numbers(d["what"]) - numbers(d.get("numbers")) - {n for x in d["days"] for n in numbers(x["words"])}
        if not given and left:
            ask("numbers", found=sorted(left), do="a day or an hour among them goes into «days», with whose it is; what "
                                                  "else they are — in «numbers» («3 — the bulbs»), and decide again")

    def title(self) -> str:
        """The numbers its title may hold: the affair's own day and hour, and a day the user gave to something else.
        A record whose own day is neither named now nor handed over may hold it: any."""
        if self.recorded and not (self.day or self.at or self.own or self.others or self.unclear) and self.asked != "move":
            return ANY
        kept = self.others + (self.own if len(self.own) > 1 or self.asked != "move" else [])
        out = {n for x in kept for n in numbers(x["words"])}
        days = [x for x in (self.day, self.end) if x]
        for x in days:
            out |= {x.day, x.year, x.year % 100}
        for x in (self.at, self.until):
            if x:
                out |= {x.hour, x.hour % 12 or 12, x.minute}
        return ",".join(map(str, sorted(out))) + ("/" + ",".join(str(x.month) for x in days) if days else "")

    def note(self) -> dict:
        """A day that is not in the date column is not lost: the record's note holds it."""
        out = ["«%s» — the day of: %s" % (x["words"], x["of"]) for x in self.others]
        # a span, a window, an hour with no day: no column holds it whole
        if len(self.own) > 1 or self.end or self.until or (self.at and not self.day):
            out += ["«%s» — the affair's own" % x["words"] for x in self.own]
        out += ["«%s» — not settled: the affair's own day, or the day of: %s" % (x["words"], x["of"])
                for x in self.unclear]
        return {"note": out + ["planned, not booked yet"] * self.planned} if out or self.planned else {}

    def past(self) -> bool:
        return self.gone(self.end, None) if self.end else self.gone(self.day, self.at)

    def gone(self, day, at) -> bool:
        if not day:
            return False
        return (dt.datetime.combine(day, at) <= self.now) if at else day < self.now.date()

    def proposed(self) -> tuple[dt.date, dt.time] | None:
        """An hour to offer: before a visit or a deadline, never at it."""
        before = self.day - dt.timedelta(days=1)
        if self.kind == "deadline":
            out = (before, EVENING)
        elif self.at is None:
            out = (self.day, MORNING)
        elif self.at < EARLY:
            out = (before, EVENING)
        else:
            x = dt.datetime.combine(self.day, self.at) - LEAD
            out = (x.date(), x.time())
        return out if dt.datetime.combine(*out) > self.now else None


def part(now=(), question=None, then=None, say=(), never=()) -> dict:
    return {"now": list(now), "question": question, "then": then or {}, "say": list(say), "never": list(never)}


def join(first: dict, second: dict) -> dict:
    """One answer made of two: the steps of both, one question — the second's, else the first's."""
    asks = second if second["question"] else first
    return part(first["now"] + second["now"], asks["question"], asks["then"],
                first["say"] + second["say"], first["never"] + second["never"])


def changed(a: Affair) -> dict:
    step = {"do": "change_record", "title": a.title(),
            "note": a.note().get("note", []) + ["no day is left «not settled» there, nor «planned, not booked yet» once "
                                                "it is agreed to"] * (not a.unclear)}
    if a.day:
        step.update(date=a.day.isoformat(), time=a.at and a.at.strftime("%H:%M"))
    return part([step, {"do": "read_back"}])


def no_link(a: Affair) -> list:
    """A row of a home of its own gets its line on the map only when the user asks for it (NOTION-14 «Write»)."""
    return [] if a.home == "other" else ["a link to it on the settings page, made or offered, that the user did not ask for"]


def record(a: Affair) -> dict:
    if a.recorded:
        return changed(a)
    steps = [{"do": "record", "home": a.home, "title": a.title(), **a.note()}]
    say = []
    if a.home == "other" and a.line == "keep":
        steps.append({"do": "line"})
    elif a.home == "other":
        say.append("no_link")
    steps.append({"do": "read_back"})
    full = a.home == "other" and a.line == "full"      # NOTION-14, the limit: the record first, then this question
    return part(steps, {"about": "full", "show": "which affair on the settings page is over, the least lately checked "
                                                 "named"} if full else None,
                {"one named": "close it, then keep this one's link", "none": part()} if full else None, never=no_link(a),
                say=say + (["repeat"] if a.repeat else []))


def event(a: Affair) -> dict:
    if not a.day:
        return part(question={"about": "day"}, then={"day": "decide again with the day", "none given": "no event is made, "
                    "said so"}, never=["a day of your own"])
    one_span(a)
    if a.past():
        return part(question={"about": "day"}, then={"day": "decide again with it"}, say=["past"])
    say = (["guest"] if a.guest else []) + ([] if a.at else ["whole_day"])
    return new_event(a, moment(a.day, a.at), say)


def new_event(a: Affair, at: str, say: list, rings=False) -> dict:
    """The one place where an event is made: only where the calendar was looked at and none of the affair stands (c_decide).
    What the AI saw there is asked for, not its word that it looked: in two live chats of seven it had not. rings: the
    event is the reminder the user asked for, so its own reminder comes at its start."""
    for look, shown in a.seen.items():
        if not isinstance(shown, list):
            ask(look, do=LOOK)
    if any(a.seen.values()) and a.standing in (None, ""):
        ask("standing", do="is one of the events in «that_day» or «by_words» this affair's own? its start → here; none of them "
                           "is → «none»")
    if a.standing == "none" and "T" in at and (any(at[11:] in str(x) for x in a.seen["that_day"]) or any(
            at in str(x).replace(" ", "T") for x in a.seen["by_words"])):
        ask("standing", do="an event stands at this very hour: it is this affair's → its start here, and no second one; it is "
                           "another affair's → «other», and the overlap is named (CAL-3)")
    step = {"do": "event", "at": at, "guest": a.guest, "repeat": a.repeat}
    if rings:
        return part([{**step, "remind_at": at}, {"do": "read_back"}], say=say)
    return with_alarm(a, {**step, **until(a)}, say, [{"do": "read_back"}])


def until(a: Affair) -> dict:
    end = a.end.isoformat() if a.end else moment(a.day, a.until) if a.until and a.day else None
    return {"end": end} if end else {}


def with_alarm(a: Affair, step: dict, say: list, then=()) -> dict:
    """The one place where an event gets its own reminder: its hour is checked as any other reminder's."""
    if not a.remind[0]:
        return part([step, *then], say=say)
    why = ("no_reminder_yet" if not a.remind[1] else "reminder_past" if a.gone(*a.remind) else
           "after_start" if moment(*a.remind) > step["at"] else None)
    if why:
        return part([step, *then], {"about": "hour"}, {"hour": AT_HOUR, "no": part()}, say=say + [why])
    return part([{**step, "remind_at": moment(*a.remind)}, *then], say=say + there(a, *a.remind))


def one_more(a: Affair) -> dict:
    """A second reminder of the platform's, beside the one that stands."""
    if a.reminders == "no":
        return part(say=["no_calendar", "nothing_reminds"])
    day, at = a.remind
    if not day or not at or a.gone(day, at):
        return part(question={"about": "hour"}, then={"answer": "decide again with it in «remind_at»", "none given":
                    part(say=["not_set"])}, say=["stays"] + ["reminder_past"] * bool(day and at))
    return set_reminder(day, at, a, ["stays"] + there(a, day, at))


def one_span(a: Affair):
    if len(a.own) > 1 and not a.end:
        ask("end", do="days on end → the last one here, the first in «date»; separate days or hours → a run for each, "
                      "with that one alone in «days»; a day and its hour → one entry of «days»")


def set_reminder(day: dt.date, at: dt.time, a: Affair, say=()) -> dict:
    return part([{"do": "reminder", "at": moment(day, at), "repeat": a.repeat}], say=say)


def offer_reminder(a: Affair, say: list) -> dict:
    """An hour before the affair, offered; the user's own where none is left."""
    hour = a.proposed()
    if not hour:
        return part(question={"about": "hour"}, then={"hour": AT_HOUR, "no": part()}, say=["no_reminder_yet"])
    return part(question={"about": "reminder", "at": moment(*hour), "repeat": a.repeat},
                then={"yes": set_reminder(*hour, a), "another hour": AT_HOUR, "no": part()}, say=say)


def remind(a: Affair, wanted: bool) -> dict:
    """The reminder, once the record is settled. wanted: the user asked not to forget it."""
    one_span(a)
    if a.past():
        return part(say=["past"])
    if a.recorded and a.asked != "move":
        stands(a)
    if a.second:
        return one_more(a)
    if a.stood:
        return left(a, wanted)
    if a.calendar == "yes" and (a.remind[1] or not a.remind[0]):
        return part(question={"about": "event", "guest": a.guest, "missing": [] if a.remind[1] else missing(a)},
                    then={"yes": EVENT_AGAIN, "no": part()}, say=["no_reminder_yet"])
    if a.remind[0]:
        return named_reminder(a)
    if a.reminders == "no":
        return part(say=["no_calendar", "nothing_reminds"])
    if not a.day:
        return part(question={"about": "day"}, then={"day": AGAIN, "none given": part(say=["not_set"])},
                    say=["no_calendar", "no_reminder_yet"], never=["a day of your own"])
    if wanted and a.at and a.kind in ("errand", "there"):
        return set_reminder(a.day, a.at, a, ["be_there"] if a.kind == "there" else [])
    return offer_reminder(a, ["no_calendar", "no_reminder_yet"])


def stands(a: Affair) -> bool:
    if a.standing in (None, ""):
        ask("standing", do=LOOK if a.calendar == "yes" else "look at the platform's scheduled tasks for a reminder of this "
                           "affair, then decide again with its day and hour, or «none»")
    return bool(a.stood)


def left(a: Affair, wanted: bool) -> dict:
    """Outside a move, the reminder that stands is left where it is: the user may have chosen that hour. It is moved to the
    hour the user names for it now, or when it would come after what it reminds of."""
    if a.remind[0] or (wanted and a.day and a.stood > moment(a.day, a.at or dt.time(23, 59))):
        return carried(a)
    return part([{"do": "reminder_stands", "at": a.stood}], say=["stays"])


def carried(a: Affair) -> dict:
    """The reminder that stands goes where the affair went; never a second one beside it."""
    if not a.day and not a.remind[0]:
        return part(question={"about": "day"}, then={"day": AGAIN}, never=["a day of your own"])
    one_span(a)
    if a.asked == "move" and not a.remind[0] and not a.hour_is_affairs:
        ask("remind_at", do="the reminder's hour after the move is not for you to guess: the user chose the old one («an hour "
                            "before») → count it again from the new day and hour; you had proposed it, or it stood at the "
                            "affair's own hour → «none»")
    hour = a.remind if a.remind[0] else (a.day, a.at) if a.at and a.kind in ("errand", "there") else a.proposed()
    if not hour or not hour[1] or a.gone(*hour):
        return part(question={"about": "hour"}, say=["still"], then={"hour": AT_HOUR, "no": part()})
    if a.stood == moment(*hour):
        return part([{"do": "reminder_stands", "at": a.stood}], say=["stays"])
    return part([{"do": "move_reminder", "from": a.stood, "at": moment(*hour), "cannot": CANNOT}],
                say=["moved"] + there(a, *hour))


def there(a: Affair, day: dt.date, at: dt.time) -> list:
    """What is wrong with the hour the user named, told and not mended: at the very hour to be there, or after it."""
    if not a.day or not a.at:
        return []
    own, it = moment(a.day, a.at), moment(day, at)
    return ["late"] if it > own else ["be_there"] if it == own and a.kind in ("there", "visit") else []


def missing(a: Affair) -> list:
    return [n for n, v in (("day", a.day), ("hour", a.at)) if not v]


def kept(a: Affair, after: dict, wanted=False) -> dict:
    """The record, then what comes after it; a health row is seen and agreed to first (HEALTH-8).
    A no to the record leaves the reminder only where the user asked not to forget."""
    if a.declined:
        return after
    if a.home == "health":
        return part(question={"about": "record", "show": row(a)}, say=["no_reminder_yet"] if wanted and not a.stood else [],
                    then={"yes": join(record(a), after), "no": after if wanted else part()}, never=no_link(a))
    return join(record(a), after)


def beside(a: Affair, after: dict) -> dict:
    """A record and a reminder or an event, both asked for: one run. What was asked by name does not wait for the yes to
    a health row, unless it ends in a question of its own."""
    if a.declined or a.home != "health" or after["question"]:
        return kept(a, after, wanted=True)
    asks = kept(a, part())
    return join(asks, part(after["now"], say=after["say"], never=after["never"]))


def row(a: Affair) -> str:
    return "the row, was → is" if a.recorded else "the row as it will stand"


def offered(a: Affair, about: str, say: list, never: list) -> dict:
    if a.recorded:                       # it is kept already: nothing to offer
        return part(say=say)
    show = "what goes where" if a.home != "health" else row(a)
    if a.home == "other" and a.line == "keep":
        show += ", and that its link is kept on the settings page: one yes covers both"
    return part(question={"about": about, "show": show}, then={"yes": record(a), "no": part()},
                say=say, never=never + ["the record before the user's yes"] + no_link(a))


def whose_day(a: Affair) -> dict:
    """A day that may be the affair's or another's: the user says whose. The affair is kept meanwhile, with no day,
    where it would have been written without a yes."""
    x = a.unclear[0]
    said = named_reminder(a) if a.remind[1] and (a.asked == "reminder" or a.asked == "not_forget"
                                                 and a.calendar != "yes") else None
    if said and a.asked == "reminder" and "note" not in a.also:     # nothing hangs on that day: it goes into the text
        return join(said, part(say=["«%s» stands in the reminder as the user said it" % x["words"]]))
    readings = ["the affair's own day", "the day of: " + x["of"]]
    out = part(question={"about": "whose_day", "day": x["words"], "readings": readings},
               then={"answer": AGAIN, "not known yet": "leave it as it is: no date, nothing set"},
               say=["no_reminder_yet"] if a.asked in ("not_forget", "reminder") and not a.stood else [],
               never=["a reminder or an event on either reading", "one reading told as the user's own word"])
    waits = a.asked in ("move", "book", "calendar", "reminder") or a.home == "health" or a.recorded
    if said:
        out["say"], out["now"] = said["say"], said["now"] if not said["question"] else []
    return out if waits else join(record(a), out)


def choose(a: Affair) -> dict:
    out = whose_day(a) if a.unclear else by_request(a)
    out["say"] = ["you took «%s» for the day of: %s, not of the affair" % (x["words"], x["of"])
                          for x in a.others] + out["say"]
    if a.standing == "unknown" and a.asked != "move":
        out["say"].append("not_seen")
    if a.stood and a.day and a.asked != "move" and not touched(out):
        out["say"].append("still")
    return out


def touched(p):
    """Whether an answer, or what follows it, does something about the reminder or the event that stands."""
    return isinstance(p, dict) and ({"still", "stays"} & set(p["say"]) or any(
        s["do"] in ("move_reminder", "reminder_stands") for s in p["now"]) or any(
        touched(x) for x in p["then"].values()))


def by_request(a: Affair) -> dict:
    if a.asked == "move":
        return move(a)
    if a.asked == "book":
        later = ["no_reminder_yet"] if a.also & {"reminder", "not_forget"} else []
        out = offered(a, "planned", ["not_booked"] + later, ["an event", "a reminder"])
        if later and out["then"]:
            out["then"]["yes"]["say"].append("once_booked")
        return out
    if a.asked == "calendar":
        if a.calendar != "yes" and "not_forget" in a.also:
            return kept(a, remind(a, wanted=True), wanted=True)
        if "reminder" in a.also:       # «a reminder in my calendar»: with no calendar, the platform's own is one
            out = named_reminder(a)
            out["say"][:0] = [] if a.calendar == "yes" else ["no_calendar"]
        elif a.calendar == "yes":
            out = event(a)
        elif "note" in a.also:
            out = part(say=["no_calendar"])
        else:
            return offered(a, "record", ["no_calendar"], ["a reminder in its place"])
        return beside(a, out) if "note" in a.also else out
    if a.asked == "reminder":
        return beside(a, named_reminder(a)) if "note" in a.also else named_reminder(a)
    if a.asked == "not_forget":
        return kept(a, remind(a, wanted=True), wanted=True)
    ahead = a.day and a.at and not a.past()
    if a.asked == "affair" and a.calendar == "yes" and ahead and not a.recorded:
        return part(question={"about": "place", "options": ["the calendar", "Notion"], "guest": a.guest},
                    then={"the calendar": EVENT_AGAIN, "Notion": kept(a, part())})
    if a.recorded and (a.calendar == "yes" or a.reminders == "yes"):
        stands(a)                         # what still stands is said, never left to ring unnoticed
    if a.stood and not a.past():
        return kept(a, left(a, wanted=False))
    if a.home in OWN_REMINDER and a.day and not a.past():
        return kept(a, remind(a, wanted=False))
    out = kept(a, part())
    if a.asked == "affair" and ahead and a.calendar != "yes":
        out["say"] += ["no_calendar", "record_silent"]
    return out


def named_reminder(a: Affair) -> dict:
    if a.reminders == "no" and a.calendar != "yes":
        if a.also & {"note", "not_forget"} or a.asked in ("not_forget", "move"):
            return part(say=["no_calendar", "nothing_reminds"])
        return offered(a, "record", ["no_calendar", "nothing_reminds"], [])
    if a.second:
        return one_more(a)
    one_span(a)
    if a.calendar == "yes" and a.day and a.at:     # the event first; its own reminder is checked with it
        return event(a)
    day, at = a.remind if a.remind[0] else (a.day, a.at)
    if not day or not at:
        return part(question={"about": "hour" if day else "day"}, then={"answer": "decide again with it", "none given":
                    part(say=["not_set"])}, say=["no_reminder_yet"], never=["a day or an hour of your own"])
    if a.gone(day, at):
        ahead = a.remind[0] and a.day and not a.past()
        return part(question={"about": "hour" if ahead else "day"}, then={"answer": "decide again with it", "none given":
                    part(say=["not_set"])}, say=["past", "no_reminder_yet"])
    if a.calendar == "yes":
        return new_event(a, moment(day, at), ["guest"] * bool(a.guest), rings=True)
    if a.recorded:
        stands(a)
    if a.kind in ("visit", "deadline") and not a.remind[0]:
        if not a.hour_is_affairs:
            ask("remind_at", do="whose hour did the user name? the reminder's («remind me at nine to pay») → put it here; "
                                "the visit's or the deadline's own («remind me of the dentist at three») → «none» here")
        return left(a, wanted=True) if a.stood else offer_reminder(a, ["no_reminder_yet"])
    if a.stood:
        return carried(a)
    alone = a.asked == "reminder" and "note" not in a.also
    return join(set_reminder(day, at, a, there(a, day, at)), part(never=["a record in its place"] if alone else []))


def move(a: Affair) -> dict:
    stands(a)
    if a.unrecorded and not a.stood and a.standing != "unknown":
        ask("asked", do="nothing of this affair stands, no record, no reminder, no event: it is a new one → decide again "
                        "with what else the message asks, «affair» where nothing")
    if not a.day:
        return part(question={"about": "day"}, then={"day": "decide again with it"}, never=["a day of your own"])
    one_span(a)
    if a.past():
        after = part(say=["past"] + ["still"] * bool(a.stood))
    elif a.stood:
        after = carried(a)
    elif "not_forget" in a.also:
        after = remind(a, wanted=True)
    elif "reminder" in a.also:
        after = named_reminder(a)
    else:
        after = event(a) if "calendar" in a.also and a.calendar == "yes" else part()
    after["say"] = (["not_seen"] if a.standing == "unknown" else []) + after["say"] + (
        ["no_calendar"] if "calendar" in a.also and a.calendar != "yes" else [])
    if a.unrecorded and "note" not in a.also:
        after["say"].append("no_record")
        return after
    out = join(record(a) if a.unrecorded else changed(a), after)
    if a.home == "health":            # a no to the row leaves the move itself: it is what the user said
        return part(question={"about": "record", "show": "the row as it will stand" if a.unrecorded else
                              "the row, was → is"}, then={"yes": out, "no": after}, say=["still"] if a.stood else [])
    return out


def plan(p: dict) -> str:
    out = []
    for s in p["now"]:
        if s["do"] == "record":
            out.append("record:" + s["home"])
        elif s["do"] in ("line", "change_record"):
            out.append(s["do"])
        elif s["do"] in ("event", "reminder", "move_reminder", "reminder_stands"):
            out.append("%s:%s" % ("event" if s["do"] == "event" else "reminder", s["at"]))
            if "remind_at" in s:              # the event's own reminder is one: check asks to see it
                out.append("reminder:" + s["remind_at"])
    out += ["title:" + s["title"] for s in p["now"] if "title" in s]
    if p["question"]:
        out.append("question:" + p["question"]["about"])
    return " ".join(out) or "nothing"


def with_plans(p, words=(), tell=True, braces=1):
    """The plan line of an answer and of each that follows it: what check asks to see beside the steps — the words the answer tells
    of, those a write keeps as written, the hour to ask of. tell: the user has not been told of a strange word yet; the first
    answer that writes it, or shows it for a yes, tells, and what follows that answer does not."""
    if not isinstance(p, dict) or "now" not in p:
        return p
    names = lambda ws: packed([w["word"] for w in ws])  # noqa: E731
    strange, writes = [w for w in words if not (w["known"] or w["told"])], any(s["do"] in WRITES for s in p["now"])
    now = bool(strange and tell and (writes or p["question"] and p["question"].get("show")))
    marks = (["tells:" + names(strange)] if now else []) + (["word:" + names(words)] if words and writes else [])
    if p["question"] and "at" in p["question"]:
        marks.append("asks:" + p["question"]["at"] + "{" * (braces - 1))
        if braces > 1:                                             # the affair's words hold such a mark themselves
            p["question"]["places"] = ["{" * braces + x + "}" * braces for x in ("hour", "day")]
    p["plan"] = " ".join([x for x in [plan(p)] if x != "nothing"] + marks) or "nothing"
    if words:
        p["never"].append("your reading of %s, or a translation of it, in the title, the note, the keywords, the line, a reminder, an event or "
                          "the answer: it stands there as the user wrote it, alone" % ", ".join("«%s»" % w["word"] for w in words))
    if now:
        p["say"].insert(0, "you do not know %s, left as written: one short phrase, only once" % ", ".join("«%s»" % w["word"] for w in strange))
    p["now"] = [{k: v for k, v in s.items() if k != "title"} for s in p["now"]]
    p["say"] = [SAY.get(s, s) for s in dict.fromkeys(p["say"])]
    p["never"] = list(dict.fromkeys(p["never"]))
    p["then"] = {k: v + ", «told» as it is now" if strange and "decide again" in str(v) and "«told»" not in str(v) and isinstance(v, str) else
                 with_plans(v, words, tell and not now, braces) for k, v in p["then"].items()}
    return p


def c_decide(d):
    asked, standing = d.get("asked") or [], d.get("standing")
    asked = asked if isinstance(asked, list) else [asked]
    if "move" in asked and "book" in asked:
        ask("asked", do="somebody else has still to agree to the new day or hour → «book» alone, with it; it is agreed to "
                        "already → without «book»")
    # what stands in a calendar is read and put right by the rule, not from here; a thing still to be agreed to moves nothing
    if d.get("calendar") == "yes" and "book" not in asked and standing != "other":
        if standing in (None, "") and ("move" in asked or d.get("second") not in (None, False, "no", "none", "false")):
            ask("standing", do=LOOK)
        if standing not in (None, "", "none"):
            return dict(BY_RULE)
    a = Affair(d)
    if a.calendar == "unknown" and (a.day or a.at or a.asked in ("calendar", "reminder", "not_forget")):
        ask("calendar", do="list the user's calendars with your tool, then decide again with «yes» or «none»")
    told = d.get("told")
    if told is None and not a.recorded and (a.stood or d.get("recorded") == "declined") and not all(w["known"] for w in a.words):
        ask("told", do="an answer about this affair has gone before: of which words do your answers in this chat, or an earlier run for this "
                       "one, already say that you do not know them? Each as it stands in «words», or []")
    # what the AI says of «told» decides; with nothing said, a record that is there had its answer, which told of them
    silent = a.recorded and told is None
    told = [plain(t) for t in (told if isinstance(told, list) else [told or ""])]
    out = with_plans(choose(a), [{**w, "told": w["word"] in told} for w in a.words], tell=not silent, braces=places_for(plain(d["what"])))
    if a.calendar == "none":
        out["never"].append("an event, made or offered")
    out["next"] = ("do «now» in order, run check, then answer in two or three short lines: what was done and where it is, all of «say» in "
                   "one sentence, the question last; a row shown before its yes stands whole; nothing of how you did it")
    return out


def strangers(title: str, allowed: str) -> set[int]:
    """The numbers of a title the plan does not know; a month's number counts only in a date of digits («05.02»)."""
    known, _, month = allowed.partition("/")
    known = numbers(known)
    if month and re.search(r"\d[./-]\d", title):
        known |= numbers(month)
    return numbers(title) - known


def same(found, wanted: str) -> bool:
    found = str(found).replace(" ", "T", 1)
    if len(wanted) == 10:                       # a whole day: an hour of its own is not one
        return found[:10] == wanted and found[10:16] in ("", "T00:00")
    return found[:len(wanted)] == wanted


def c_check(d):
    if not isinstance(need(d, "plan"), str):
        refuse("unknown_value", field="plan", value=d["plan"], allowed=["the line «plan» as decide gave it"])
    wanted = dict((w.split(":", 1) + [""])[:2] for w in d["plan"].split() if w != "nothing")
    lacks, extra, lost = [], [], []
    names = lambda key: unpacked(wanted[key]) if key in wanted else []  # noqa: E731
    kept = names("word")

    def seen(key):
        v = d.get(key)
        if v in (None, "", "none", False):
            return None
        if v == BEFORE or (key, v) == ("line", ASKED):
            return None if key not in wanted else v
        if key in ("record", "line") and v not in ("read back", "not read back"):
            refuse("unknown_value", field=key, value=v, allowed=["read back", "not read back", BEFORE, "none"] + [ASKED] * (key == "line"))
        if v is True:
            refuse("unknown_value", field=key, value=v, allowed=["what it is, as the first lines say", "none"])
        return v

    if "record" in wanted or "change_record" in wanted:
        if seen("record") == "not read back":
            lacks.append({"what": "record", "do": "read it back, and write it only if it is not there: until then it is "
                                                  "not «recorded»"})
        elif seen("record") != "read back":
            lacks.append({"what": "record", "do": "write it now and read it back: until then it is not «recorded»"})
        elif not d.get("title"):
            lacks.append({"what": "title", "do": "hand the record's title as it reads in Notion, and run check again"})
        else:
            lost_words = absent(kept, plain(d["title"])) if "record" in wanted else []
            if lost_words:
                lacks.append({"what": "title", "found": lost_words, "do": "the word stands in the title as the user wrote it, letter for "
                              "letter, each in a place of its own: put it back, read it back"})
            strange = set() if wanted.get("title") == ANY else strangers(without(kept, plain(d["title"])), wanted.get("title", "")) - numbers(d.get("numbers"))
            if strange:
                lacks.append({"what": "title", "found": sorted(strange), "do": "a day or an hour there that is not "
                              "the affair's own — an old one, or one the user never said is something else's — comes "
                              "out of the title now, read it back; what is no day and no hour is told in «numbers»"})
    elif seen("record"):
        extra.append({"what": "record", "do": "written in this answer: say that it was before the user's yes, offer to "
                                              "remove it; there before → «stood before»"})
    if "line" in wanted and seen("line") in ("not read back", BEFORE, ASKED):
        lacks.append({"what": "line", "do": "read it on the settings page, and add it only if it is not there"})
    elif "line" in wanted and seen("line") != "read back":
        lacks.append({"what": "line", "do": "add its link on the settings page now and read it back: the yes to the record "
                      "covers it, do not ask; no «Affairs» there yet → this line brings the heading (NOTION-14); "
                      "only if the write itself failed, say that the link is not there"})
    elif "line" not in wanted and wanted.get("record") in OWN_REMINDER and seen("line"):
        extra.append({"what": "line", "do": "a row of that home gets no link on the settings page unless the user asked (NOTION-14): "
                      "added in this answer → say in a sentence, no question, that it is there and goes at the user's word; "
                      "there before → «stood before»; the user asked for it and the page is within its 20 lines → «asked for»; over them → "
                      "it went in too early: say so and ask which affair is over; no line is taken away without the user's yes to that (NOTION-14)"})
    for key in ("reminder", "event"):
        got = seen(key)
        if key in wanted and got == "not read back":
            lost.append({"what": key, "at": wanted[key], "do": "look once more whether it is there: it is → hand its day and "
                         "hour to check. It is not, or you cannot look → no second try on your own: say it is not confirmed, "
                         "and end the answer with one question, whether to try again (CORE-3)"})
        elif key in wanted and not got:
            lacks.append({"what": key, "at": wanted[key], "do": "not tried yet → make it now; tried, with no word that it is "
                          "made → look whether it is there, and hand «not read back» where you cannot see it; your tool "
                          "refused → say plainly that it is not set"})
        elif key in wanted and got == BEFORE:
            lacks.append({"what": key, "at": wanted[key], "do": "hand the day and hour it stands at now, and run check again"})
        elif key in wanted and ABROAD.search(str(got).replace(" ", "T", 1)) and str(got).endswith(("Z", "00:00")):
            lacks.append({"what": key, "at": wanted[key], "found": got, "do": "that is another time zone's hour: hand it in the "
                          "user's own, with no offset, and run check again"})
        elif key in wanted and not same(got, wanted[key]):
            lacks.append({"what": key, "at": wanted[key], "found": got, "do": "it stands at another hour: put it right"})
        elif got and key not in wanted and not (key == "reminder" and "event" in wanted):   # the event's own, not one more
            extra.append({"what": key, "found": got, "do": "made in this answer: the user did not ask for it, say so, offer "
                                                           "to remove it; there before → «stood before»"})
    tells = str(d.get("tells") or "")
    unknown = names("tells")
    unsaid = absent(unknown, plain(tells))
    if unsaid:
        lacks.append({"what": "tells", "words": unsaid, "do": "hand the phrase of your answer on this word, word for word: you do not know it, "
                      "left as written. The word stands in it letter for letter, in quotes where an ending or a dash follows it"})
    elif unknown and length(without(unknown, plain(tells))) > SHORT + 4 * (len(unknown) - 1):
        lacks.append({"what": "tells", "found": tells, "do": "too long for the user: %d words at most beside the name, four "
                      "more for each further name" % SHORT})
    if kept and d.get("reading") is None:
        lacks.append({"what": "reading", "words": kept, "do": "read back the title, the note, the keywords, the line and the "
                      "reminder's text: where does your reading of the word stand, or its translation? → «reading», or none"})
    elif kept and re.search(r"\w", re.sub(r"\b(none|no|nowhere|null|false)\b", "", str(
            list(d["reading"].values()) if isinstance(d["reading"], dict) else d["reading"]), flags=re.I)):
        lacks.append({"what": "reading", "words": kept, "found": d["reading"], "do": "take it out there now, the word alone stays, "
                      "as the user wrote it, and read it back; nothing of it is said to the user"})
    asks = str(d.get("asks") or "")
    waits = asks.strip().lower() == "waits"
    end = filled(asks, wanted["asks"], list(dict.fromkeys(kept + unknown))) if "asks" in wanted and not waits else None
    if "asks" in wanted and not waits and not end and seen("question") == wanted.get("question"):
        lacks.append({"what": "asks", "at": wanted["asks"].rstrip("{"), "found": d.get("asks"), "do": "hand the question as the user will read it, with "
                      "{hour} where this hour stands, {day} for the number of this day — or the marks decide gave in «places» —, no digit of your own "
                      "and no other hour in words"})
    if "question" in wanted and seen("question") != wanted["question"]:
        lacks.append({"what": "question", "about": wanted["question"], "do": "end the answer with this one question"})
    if "question" not in wanted and seen("question"):
        extra.append({"what": "question", "do": "leave it out"})
    if lost:                              # that question is the answer's one, and what is not known to be there waits for it
        lacks = [x for x in lacks if x["what"] not in ("question", "asks")]
    complete = not lacks and not extra and not lost
    return {"complete": complete, "missing": lacks, "too_much": extra, **({"unconfirmed": lost} if lost else {}),
            **({"holds": tells} if (complete or lost) and unknown and not any(x["what"] == "tells" for x in lacks) else {}),
            **({"end": end} if complete and end else {})}


COMMANDS = {"decide": c_decide, "check": c_check}


def run(command: str, data) -> dict:
    if command not in COMMANDS:
        return {"status": "refuse", "reason": "unknown_command", "commands": sorted(COMMANDS)}
    if not isinstance(data, dict):
        return {"status": "refuse", "reason": "input_not_an_object"}
    data = {k: None if isinstance(v, str) and v.strip().lower() in ("null", "") else v for k, v in data.items()}
    try:
        return {"status": "ok", **COMMANDS[command](data)}
    except dates.Answer as a:
        return a.body


def main(argv=None) -> int:
    return dates.cli(argv, run, "affair.py", sorted(COMMANDS))


if __name__ == "__main__":
    sys.exit(main())
