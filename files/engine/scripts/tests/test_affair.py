"""The affair module: what goes where, and what an answer left undone. The messages are those of the fifth
run of the affairs map (memory-files #2280, X01 to X39), which no longer serve as an exam."""
import hashlib
import itertools
import json
import random
import string
import subprocess
import sys
import unicodedata
import unittest
from pathlib import Path

from engine.scripts import affair

SCRIPT = Path(affair.__file__)
NOW = "2026-12-23T12:00"


def run(command, **data):
    return affair.run(command, data)


def decide(asked, kind="errand", home="other", date=None, time=None, **more):
    data = {"what": "x", "words": [], "asked": asked, "kind": kind, "home": home, "date": date, "time": time,
            "days": [{"words": "%s %s" % (date or "", time or ""), "whose": "affair"}] if date or time else [],
            "calendar": "none", "reminders": "yes", "tz": "Asia/Jerusalem", "now": NOW,
            "recorded": "yes" if "move" in str(asked) else None,
            "standing": "none" if more.get("calendar") == "yes" else None,      # looked at, and nothing of it there
            "that_day": [] if more.get("calendar") == "yes" else None,
            "by_words": [] if more.get("calendar") == "yes" else None}
    return run("decide", **{**data, **more})


def bare(out):
    """The plan without what a title may hold and the hour a question offers."""
    return " ".join(w for w in out["plan"].split() if not w.startswith(("title:", "asks:", "tells:")))


def branches(out):
    """An answer and every answer that follows it."""
    return [out] + [b for after in out["then"].values() if isinstance(after, dict) for b in branches(after)]


def moves(out):
    """Every step and every question of an answer and of what follows it."""
    if not isinstance(out, dict):
        return []
    here = [s["do"] for s in out["now"]] + ([out["question"]["about"]] if out["question"] else [])
    return here + [m for after in out["then"].values() for m in moves(after)]


class WithNoCalendar(unittest.TestCase):
    """The stand of the run: no calendar, one-time reminders work."""

    def test_the_plan_of_each_kind_of_message(self):
        day = "2027-01-12"
        cases = {
            "X02 not to forget a call": (("not_forget",), "errand", "other", "2027-01-07", "09:40",
                                         "record:other line reminder:2027-01-07T09:40"),
            "X13 not to forget to pick up": (("not_forget",), "there", "other", day, "18:25",
                                             "record:other line reminder:2027-01-12T18:25"),
            "X16 not to forget a class": (("not_forget",), "visit", "other", "2027-01-25", "19:15",
                                          "record:other line question:reminder"),
            "X04 not to forget a scan": (("not_forget",), "visit", "health", "2027-01-21", "08:35", "question:record"),
            "X22 not to forget, no hour": (("not_forget",), "visit", "other", "2027-02-08", None,
                                           "record:other line question:reminder"),
            "X30 not to forget a doctor, no day": (("not_forget",), "visit", "health", None, None, "question:record"),
            "X11 a test to come": (("affair",), "visit", "health", "2027-01-13", "07:35", "question:record"),
            "X03 a payment": (("affair",), "deadline", "money", "2027-01-07", None, "record:money question:reminder"),
            "X24 a licence to renew, no number": (("affair",), "deadline", "other", "2027-02-08", None,
                                                  "record:other line"),
            "X29 sign me up with the tailor": (("note", "book"), "visit", "other", "2027-02-09", "16:15",
                                               "question:planned"),
            "X01 add, day and hour": (("affair",), "errand", "other", "2027-01-05", "09:25", "record:other line"),
            "X23 the calendar by name": (("calendar",), "visit", "other", "2027-01-09", "13:20", "question:record"),
            "X05 remind me": (("reminder",), "errand", "other", "2027-01-20", "08:50", "reminder:2027-01-20T08:50"),
            "X08 write down": (("note",), "errand", "other", "2027-01-27", "07:30", "record:other line"),
            "X34 an errand on a day": (("affair",), "there", "other", "2027-02-10", None, "record:other line"),
        }
        for name, (asked, kind, home, date, time, want) in cases.items():
            with self.subTest(name):
                self.assertEqual(bare(decide(list(asked), kind, home, date, time)), want)

    def test_an_event_is_never_made_or_offered(self):
        for asked in affair.ORDER[1:]:
            for home in affair.HOMES:
                for date, time in ((None, None), ("2027-01-12", None), ("2027-01-12", "10:00")):
                    with self.subTest(asked=asked, home=home, date=date, time=time):
                        self.assertNotIn("event", moves(decide([asked], "visit", home, date, time, remind_at="none")))

    def test_a_reminder_not_asked_for_waits_for_the_yes(self):
        for asked, home in (("affair", "money"), ("affair", "documents"), ("affair", "health"), ("note", "money"),
                            ("book", "other"), ("calendar", "other"), ("affair", "other"), ("note", "other")):
            out = decide([asked], "errand", home, "2027-01-12", "18:25")
            self.assertNotIn("reminder", [s["do"] for s in out["now"]], (asked, home))

    def test_health_is_seen_first_and_the_reminder_comes_after_the_record(self):
        out = decide(["not_forget"], "visit", "health", "2027-01-21", "08:35")
        self.assertEqual(out["now"], [])
        yes = out["then"]["yes"]
        self.assertEqual([s["do"] for s in yes["now"]], ["record", "read_back"])
        self.assertEqual(yes["question"], {"about": "reminder", "at": "2027-01-20T20:00", "repeat": False})
        self.assertEqual(yes["then"]["yes"]["plan"], "reminder:2027-01-20T20:00")

    def test_the_hour_offered_is_before_a_visit_never_at_it(self):
        at = lambda *a: decide(["not_forget"], *a)["question"]["at"]  # noqa: E731
        self.assertEqual(at("visit", "other", "2027-02-02", "18:30"), "2027-02-02T16:30")
        self.assertEqual(at("visit", "other", "2027-02-02", "08:30"), "2027-02-01T20:00")
        self.assertEqual(at("visit", "other", "2027-02-08", None), "2027-02-08T09:00")
        self.assertEqual(at("deadline", "other", "2027-02-08", "12:00"), "2027-02-07T20:00")

    def test_no_day_is_asked_never_made_up(self):
        out = decide(["not_forget"], "visit", "other")
        self.assertEqual(bare(out), "record:other line question:day")
        self.assertIn("a day of your own", out["never"])
        self.assertEqual(decide(["reminder"], date="2027-01-12")["plan"], "question:hour")

    def test_booking_wins_over_every_other_word(self):
        out = decide(["affair", "note", "calendar", "book"], "visit", "other", "2027-01-23", "19:30")
        self.assertEqual((out["now"], out["question"]["about"]), ([], "planned"))
        self.assertEqual(bare(out["then"]["yes"]), "record:other line")

    def test_the_yes_to_a_record_covers_its_link(self):   # Y07, Y27 of the full probe, 23.12.2026
        for asked in ("book", "calendar"):
            self.assertIn("link", decide([asked], "visit", "other", "2027-01-23", "19:30")["question"]["show"])
            for kw in ({"home": "money"}, {"line": "not_wanted"}):
                out = decide([asked], "visit", **{"home": "other", "date": "2027-01-23", "time": "19:30", **kw})
                self.assertNotIn("link", out["question"]["show"], kw)

    def test_a_record_and_a_reminder_both_asked_for_are_one_run(self):
        """The last reading, 23.12.2026: two runs in the order of the user's words ended in a second event."""
        dentist = dict(kind="visit", date="2027-01-12", time="15:00", remind_at="2027-01-12T14:00")
        out = decide(["note", "reminder"], **dentist)
        self.assertEqual((bare(out), out["question"]), ("record:other line reminder:2027-01-12T14:00", None))
        out = decide(["note", "reminder"], home="health", **dentist)     # what has its hour does not wait for the row's yes
        self.assertEqual(bare(out), "reminder:2027-01-12T14:00 question:record")
        self.assertEqual((bare(out["then"]["yes"]), out["then"]["no"]["plan"]), ("record:health", "nothing"))
        out = decide(["note", "calendar"], "deadline", "money", "2027-01-01", calendar="yes", guest="Dana")
        self.assertEqual((bare(out), out["question"]), ("record:money event:2027-01-01", None))
        out = decide(["note", "calendar"], "visit", date="2027-01-12", time="15:00")
        self.assertEqual((bare(out), out["question"]), ("record:other line", None))
        self.assertIn(affair.SAY["no_calendar"], out["say"])
        self.assertEqual(decide(["note", "book"], date="2027-01-12")["question"]["about"], "planned")

    def test_a_reminder_in_a_calendar_there_is_none_of_is_the_platform_s(self):
        out = decide(["calendar", "reminder"], date="2027-01-12", time="10:00")
        self.assertEqual(out["plan"], "reminder:2027-01-12T10:00")
        self.assertIn(affair.SAY["no_calendar"], out["say"])

    def test_a_clock_it_cannot_read_is_refused(self):
        self.assertEqual(decide(["note"], now="14:40")["field"], "now")

    def test_a_past_day_gets_a_record_and_no_reminder(self):
        out = decide(["not_forget"], "errand", "other", "2026-12-22", "10:00")
        self.assertEqual(bare(out), "record:other line")
        self.assertEqual(decide(["reminder"], date="2026-12-22", time="10:00")["plan"], "question:day")

    def test_no_reminders_on_the_platform(self):
        out = decide(["not_forget"], date="2027-01-12", time="10:00", reminders="no")
        self.assertEqual(bare(out), "record:other line")
        self.assertIn(affair.SAY["nothing_reminds"], out["say"])

    def test_the_settings_page_full_or_not_wanted(self):
        for line, plan in (("full", "record:other question:full"), ("not_wanted", "record:other")):
            out = decide(["affair"], date="2027-01-12", line=line)
            self.assertEqual(bare(out), plan)
            self.assertIn(affair.SAY["no_link"], out["say"])
        out = decide(["not_forget"], "visit", "other", "2027-01-12", "10:00", line="full")
        self.assertEqual(bare(out), "record:other question:reminder")    # one question, the reminder's

    def test_a_repeat_is_carried_and_said(self):
        out = decide(["affair"], date="2027-01-10", time="18:50", repeat=True)
        self.assertIn(affair.SAY["repeat"], out["say"])
        self.assertTrue(decide(["reminder"], date="2027-01-10", time="18:50", repeat=True)["now"][0]["repeat"])

    def test_a_move_takes_its_reminder_along(self):
        move = dict(asked=["move"], date="2027-01-11", time="12:20")
        self.assertEqual(decide(**move)["ask"], "standing")
        self.assertEqual(bare(decide(**move, standing="none")), "change_record")
        self.assertEqual(decide(**move, standing="2027-01-08T15:35")["ask"], "remind_at")
        out = decide(**move, standing="2027-01-08T15:35", remind_at="none")
        self.assertEqual(bare(out), "change_record reminder:2027-01-11T12:20")
        self.assertEqual(decide(**move, kind="visit", home="health", standing="none")["plan"], "question:record")


class WithACalendar(unittest.TestCase):
    def decide(self, *a, **k):
        return decide(*a, calendar="yes", guest="Dana", **k)

    def test_the_place_is_one_question_for_a_bare_affair_ahead(self):
        out = self.decide(["affair"], "visit", "other", "2027-01-12", "10:00")
        self.assertEqual((out["now"], out["question"]["about"]), ([], "place"))
        self.assertEqual(out["then"]["the calendar"], affair.EVENT_AGAIN)
        self.assertEqual(bare(out["then"]["Notion"]), "record:other line")

    def test_an_event_by_name_is_made_and_keeps_no_record(self):
        self.assertEqual(self.decide(["calendar"], "visit", "other", "2027-01-12", "10:00")["plan"],
                         "event:2027-01-12T10:00")
        whole = self.decide(["calendar"], "visit", "other", "2027-01-12")
        self.assertEqual(whole["plan"], "event:2027-01-12")
        self.assertIn(affair.SAY["whole_day"], whole["say"])

    def test_not_to_forget_never_invites_the_guest_unasked(self):
        out = self.decide(["not_forget"], "errand", "other", "2027-01-12", "10:00")
        self.assertEqual(bare(out), "record:other line question:event")
        self.assertEqual(out["question"]["guest"], "Dana")


DINNER = {"words": "5 February 2027 at 16:30", "whose": "unclear", "of": "the dinner"}


class WhoseDay(unittest.TestCase):
    """The second run of the probe, Y12: «send the invitation to the dinner on 5 February 2027 at 16:30» was taken
    for the dinner's day in silence, and later called so to the user, who had not said it."""

    def test_a_day_that_may_be_either_is_asked_about_and_the_affair_is_kept(self):
        for asked in ("not_forget", "note", "affair"):
            for date in (None, "2027-02-05"):     # whichever reading the AI put in the fields
                with self.subTest(asked=asked, date=date):
                    out = decide([asked], date=date, days=[DINNER])
                    self.assertEqual(out["plan"], "record:other line title: question:whose_day")
                    self.assertEqual(out["question"]["day"], DINNER["words"])
                    self.assertIn("the dinner", out["question"]["readings"][1])
                    self.assertIn(DINNER["words"], out["now"][0]["note"][0])     # no answer → the day is not lost

    def test_where_a_yes_comes_first_nothing_is_written(self):
        for more in (dict(asked=["book"]), dict(asked=["calendar"]), dict(asked=["reminder"]), dict(asked=["move"]),
                     dict(asked=["affair"], home="health"), dict(asked=["note"], recorded="yes")):
            self.assertEqual(decide(**more, days=[DINNER])["plan"], "question:whose_day", more)
        out = decide(["affair"], calendar="yes", days=[DINNER])     # no answer comes → the affair is not lost
        self.assertEqual(bare(out), "record:other line question:whose_day")

    def test_no_reading_sets_a_reminder_or_an_event(self):
        for asked in affair.ORDER:
            for home in affair.HOMES:
                for cal in ("yes", "none"):
                    out = decide([asked], "errand", home, "2027-02-05", "16:30", days=[DINNER], calendar=cal)
                    self.assertFalse({"reminder", "event", "move_reminder"} & set(moves(out)), (asked, home, cal))

    def test_the_answer_puts_the_same_record_right(self):
        dinner = {**DINNER, "whose": "other"}
        said = dict(asked=["not_forget"], date="2027-02-01", time="10:00", recorded="yes",
                    days=[dinner, {"words": "1 February at 10:00", "whose": "affair"}])
        self.assertEqual(decide(**said)["ask"], "standing")
        for standing, step in (("none", "reminder"), ("2027-02-05T16:30", "move_reminder"),
                               ("2027-02-01T10:00", "reminder_stands")):
            out = decide(**said, standing=standing)
            self.assertEqual(bare(out), "change_record reminder:2027-02-01T10:00")
            self.assertEqual(moves(out), ["change_record", "read_back", step])   # one record, one reminder
        row = decide(["note"], home="health", date="2027-02-01", recorded="yes", standing="none")
        self.assertEqual((row["question"]["show"], moves(row).count("record")), ("the row, was → is", 1))
        self.assertTrue(bare(row["then"]["yes"]).startswith("change_record"))

    def test_a_day_that_is_plainly_another_s_is_told_and_not_asked_about(self):
        receipt = {"words": "19 January 2027", "whose": "other", "of": "the receipt"}
        out = decide(["note"], days=[receipt])
        self.assertEqual((bare(out), out["question"]), ("record:other line", None))
        self.assertTrue(any("the receipt" in s for s in out["say"]))
        out = decide(["note"], date="2027-03-02", days=[receipt, {"words": "2 March", "whose": "affair"}])
        self.assertEqual((bare(out), out["question"]), ("record:other line", None))
        self.assertEqual(decide(["not_forget"], days=[receipt])["question"]["about"], "day")

    def test_the_fields_and_the_words_must_agree(self):
        own = {"words": "tomorrow at ten", "whose": "affair"}
        self.assertEqual(decide(["note"], days=None)["field"], "days")
        self.assertEqual(decide(["note"], days="none")["reason"], "unknown_value")
        self.assertEqual(decide(["note"], days=[{"words": "5 May", "whose": "other"}])["field"], "of")
        self.assertEqual(decide(["note"], days=[own])["ask"], "date")
        self.assertEqual(decide(["note"], date="2027-02-05", days=[])["ask"], "days")
        self.assertEqual(decide(["note"], date="2027-02-05", days=[own, DINNER])["ask"], "days")

    def test_a_number_left_in_the_affair_is_accounted_for(self):
        for what in ("send the invitation to the dinner on 5 February", "Rendez-vous le 5 mai",
                     "\u0665 \u0645\u0627\u0631\u0633"):
            self.assertEqual(decide(["note"], what=what, words=[{"word": what, "may_be": ["x"]}])["ask"], "numbers", what)
        self.assertEqual(decide(["note"], what="buy 3 bulbs", numbers="3 — the bulbs",
                                words=[{"word": "bulbs", "may_be": ["x"]}], rest=["buy"])["status"], "ok")
        self.assertEqual(decide(["note"], what="find the receipt of 19 January", words=[{"word": "find", "may_be": ["x"]}, {"word": "receipt", "may_be": ["x"]}], rest=["the", "of"],
                                days=[{"words": "19 January", "whose": "other", "of": "the receipt"}])["status"], "ok")
        self.assertEqual(decide(["note"], what="buy 3 bulbs", words=[{"word": "bulbs", "may_be": ["x"]}], rest=["buy"], date="2027-02-05")["status"], "ok")


class SomebodyElsesPlace(unittest.TestCase):
    def test_a_place_to_be_got_is_said_not_to_be_booked_and_kept_as_planned(self):
        out = decide(["book"], "visit", "other", "2027-02-23", "15:35")
        self.assertEqual(out["say"], [affair.SAY["not_booked"]])
        self.assertIn("planned, not booked yet", out["then"]["yes"]["now"][0]["note"])
        for also in ("reminder", "not_forget"):       # asked for too: said not to be set, never dropped in silence
            out = decide(["book", also], date="2027-02-23", time="15:35")
            self.assertIn(affair.SAY["no_reminder_yet"], out["say"])
            self.assertIn(affair.SAY["once_booked"], out["then"]["yes"]["say"])


class NeverGuess(unittest.TestCase):
    def test_a_calendar_not_looked_at_is_asked_of_the_tool(self):
        self.assertEqual(decide(["affair"], home="money", date="2027-01-25", calendar="unknown")["ask"], "calendar")
        self.assertEqual(decide(["affair"], home="money", date="2027-01-25", calendar=None)["ask"], "calendar")
        self.assertEqual(decide(["note"], calendar="unknown")["status"], "ok")

    def test_a_word_of_its_own_is_refused(self):
        for more in ({"kind": "trip"}, {"home": "inbox"}, {"calendar": "maybe"}, {"reminders": None}):
            self.assertEqual(decide(**{"asked": ["affair"], **more})["reason"], "unknown_value")
        self.assertEqual(decide(["buy"])["reason"], "unknown_value")
        self.assertEqual(run("decide", asked=["note"])["reason"], "missing")
        self.assertEqual(decide(["note"], date="12/01/2027")["status"], "refuse")
        self.assertEqual(run("choose")["reason"], "unknown_command")


class TheSecondTurn(unittest.TestCase):
    """What the reading before the release found (23.12.2026): a record that is there, a move, an answer that came."""
    MOVE = dict(asked=["move"], kind="visit", standing="2027-01-08T10:00")

    def test_the_day_a_record_holds_need_not_be_said_again(self):
        out = decide(["not_forget"], "visit", date="2027-05-05", time="10:00", days=[], recorded="yes", standing="none")
        self.assertEqual(bare(out), "change_record question:reminder")
        self.assertTrue(run("check", plan=out["plan"], record="read back", title="The dentist, 5 May 10:00",
                            question="reminder", asks="At {hour}?")["complete"])
        self.assertEqual(decide(["not_forget"], date="2027-05-05", days=[])["ask"], "days")

    def test_an_answer_is_not_asked_for_again(self):
        out = decide(["not_forget"], "visit", "health", "2027-01-12", "10:00", recorded="declined")
        self.assertEqual(out["plan"], "question:reminder asks:2027-01-11T20:00")
        out = decide(["not_forget"], calendar="yes")
        self.assertEqual((out["question"]["about"], out["then"]["yes"]), ("event", affair.EVENT_AGAIN))
        event = dict(asked=["calendar"], kind="visit", date="2027-01-12", time="10:00", calendar="yes", recorded="yes")
        self.assertEqual(decide(**event, that_day=None)["ask"], "that_day")
        out = decide(**event)
        self.assertEqual(out["plan"], "event:2027-01-12T10:00")
        self.assertIn(affair.SAY["not_set"], decide(["reminder"], date="2027-01-12")["then"]["none given"]["say"])

    def test_a_move_keeps_what_the_user_did_not_change(self):
        self.assertEqual(decide(**self.MOVE, date="2027-01-15")["ask"], "time")
        self.assertEqual(decide(**self.MOVE, time="12:00")["ask"], "date")
        day = decide(**self.MOVE, date="2027-01-15", time="none", remind_at="none")
        self.assertEqual(bare(day), "change_record reminder:2027-01-15T09:00")

    def test_a_move_of_what_has_no_record_changes_none(self):
        """A live chat, 23.12.2026: a reminder set by name, then moved; «recorded» was left null, and the user was asked
        about a row there was none of while the reminder waited at the old day."""
        self.assertEqual(decide(**self.MOVE, date="2027-01-12", time="10:00", recorded=None)["ask"], "recorded")
        day = dict(date="2027-01-12", time="10:00", recorded="no")
        out = decide(**self.MOVE, **day, remind_at="none")
        self.assertEqual(out["plan"], "reminder:2027-01-11T20:00")
        self.assertIn(affair.SAY["no_record"], out["say"])
        self.assertEqual(decide(**{**self.MOVE, "standing": "none"}, **day)["ask"], "asked")

    def test_a_move_says_what_it_could_not_do_and_sets_what_was_asked(self):
        out = decide(**{**self.MOVE, "standing": "unknown"}, date="2027-01-12", time="10:00")
        self.assertEqual((bare(out), out["say"]), ("change_record", [affair.SAY["not_seen"]]))
        out = decide(**self.MOVE, date="2026-12-01", time="10:00")
        self.assertEqual((bare(out), out["say"]), ("change_record", [affair.SAY["past"], affair.SAY["still"]]))
        out = decide(["move", "reminder"], date="2027-01-12", time="10:00", standing="none")
        self.assertEqual(bare(out), "change_record reminder:2027-01-12T10:00")

    def test_what_stands_gets_no_second_one(self):
        at = dict(date="2027-01-12", time="10:00", recorded="yes")
        self.assertEqual(moves(decide(["reminder"], **at, standing="2027-01-12T10:00")), ["reminder_stands"])
        other = decide(["reminder"], **at, standing="2027-01-08T10:00")          # another hour named now: moved, and said
        self.assertEqual((moves(other), other["say"]), (["move_reminder"], [affair.SAY["moved"]]))
        note = decide(["note"], **at, standing="2027-01-08 10:00:00")     # an addition leaves the hour the user chose
        self.assertEqual((moves(note)[-1], bare(note)), ("reminder_stands", "change_record reminder:2027-01-08T10:00"))
        self.assertIn(affair.SAY["stays"], note["say"])
        gone = decide(["note"], date="2026-12-22", recorded="yes", standing="2027-01-08T10:00")
        self.assertIn(affair.SAY["still"], gone["say"])
        out = decide(["calendar"], **at)     # «write it down and put it in the calendar», the second run, no calendar
        self.assertEqual((out["plan"], out["say"]), ("nothing", [affair.SAY["no_calendar"]]))

    def test_what_stands_in_a_calendar_is_left_to_the_rule(self):
        """Four readings of #133 in a row found the script wrong here, each time in another way: a second invitation, a past
        hour, an event that could not be seen, a start taken for the affair's own hour. What an event holds is read."""
        at = dict(date="2027-01-12", time="10:00", calendar="yes", guest="Dana")
        for asked in affair.ORDER:
            if asked == "book":
                continue
            for standing in ("2027-01-12T10:00", "2027-01-12T09:00", "2027-01-12", "unknown"):
                for more in ({}, {"recorded": "yes"}, {"recorded": "no"}, {"second": True, "remind_at": "2027-01-12T09:30"}):
                    out = decide([asked], "visit", **at, **more, standing=standing)
                    self.assertEqual((out["status"], "now" in out), ("rule", False), (asked, standing, more))
                    self.assertIn("NOTION-14", out["by"])
        self.assertEqual(decide(["move"], "visit", **at, standing=None)["ask"], "standing")
        self.assertEqual(decide(["reminder"], "visit", **at, second=True, standing=None)["ask"], "standing")
        self.assertEqual(bare(decide(["move"], "visit", **at)), "change_record")       # looked at, and nothing is there

    def test_a_move_still_to_be_agreed_to_moves_nothing(self):
        """Tolik's fourth reading of #133: «move it to Friday if the clinic agrees, arrange it with them» went to the rule of a
        move that has happened."""
        at = dict(kind="visit", date="2027-01-15", time="10:00", standing="2027-01-14T10:00", guest="Dana")
        for calendar in ("yes", "none"):
            self.assertEqual(decide(["move", "book"], **at, calendar=calendar)["ask"], "asked")
            for recorded in ("yes", "no"):
                out = decide(["book"], **at, calendar=calendar, recorded=recorded)
                self.assertEqual((out["status"], out["now"]), ("ok", []))
                self.assertFalse({"event", "move_reminder", "reminder"} & set(moves(out)))
                self.assertTrue({affair.SAY["not_booked"], affair.SAY["still"]} <= set(out["say"]))

    def test_an_event_is_made_only_where_the_calendar_was_looked_at(self):
        """Tolik's third reading of #133: an event made in another chat, no record, and «standing» left out."""
        visit = dict(kind="visit", date="2027-01-12", time="15:00", calendar="yes", guest="Dana", that_day=None)
        for asked, more in ((["reminder"], {}), (["calendar"], {}), (["calendar", "reminder"], {"remind_at": "2027-01-12T09:00"}),
                            (["note", "calendar"], {}), (["reminder"], {"date": None, "time": None, "days": [
                                {"words": "at nine", "whose": "reminder"}], "remind_at": "2027-01-12T09:00"})):
            out = decide(asked, **{**visit, **more})
            self.assertEqual((out["ask"], out["do"]), ("that_day", affair.LOOK), asked)      # «standing: none» is no look
            self.assertEqual(decide(asked, **{**visit, **more, "that_day": "nothing there"})["ask"], "that_day")
            for seen in ([], ["Swimming, 12 January, 18:00"]):
                self.assertIn("event", moves(decide(asked, **{**visit, **more, "that_day": seen})))
            # Tolik's fourth reading: Friday's list was read, and the visit stood on Thursday
            self.assertEqual(decide(asked, **{**visit, **more, "that_day": [], "by_words": None})["ask"], "by_words")
            for seen in ({"that_day": ["Dentist, 12 January, 11:00"]}, {"by_words": ["Dentist, 11 January, 15:00"]}):
                self.assertEqual(decide(asked, **{**visit, **more, "that_day": [], "standing": None, **seen})["ask"], "standing")
                self.assertEqual(decide(asked, **{**visit, **more, "that_day": [], **seen,
                                                  "standing": "2027-01-11T15:00"})["status"], "rule")
        for asked in (["not_forget"], ["affair"]):       # only a question now: the look comes with the yes
            self.assertEqual({k: v for k, v in decide(asked, **visit)["then"].items() if isinstance(v, str)}.popitem()[1],
                             affair.EVENT_AGAIN)

    def test_the_reminder_s_hour_is_not_the_visit_s(self):
        dentist = dict(kind="visit", date="2027-01-12", time="15:00")
        self.assertEqual(decide(["reminder"], **dentist)["ask"], "remind_at")
        out = decide(["reminder"], **dentist, remind_at="none")
        self.assertEqual((out["now"], out["question"]["at"]), ([], "2027-01-12T13:00"))
        self.assertEqual(decide(["reminder"], **dentist, remind_at="2027-01-12T14:00")["plan"], "reminder:2027-01-12T14:00")
        self.assertEqual(bare(decide(["not_forget"], **dentist, remind_at="2027-01-12T14:00")),
                         "record:other line reminder:2027-01-12T14:00")
        self.assertEqual(decide(["reminder"], **dentist, remind_at="2027-01-12")["question"]["about"], "hour")
        self.assertEqual(decide(["reminder"], **dentist, remind_at="2026-12-20T10:00")["question"]["about"], "hour")
        before = {"words": "an hour before", "whose": "reminder"}
        self.assertEqual(decide(["reminder"], **dentist, days=[{"words": "12 January at 15:00", "whose": "affair"},
                                                               before])["ask"], "remind_at")
        self.assertEqual(decide(["note"], **dentist, remind_at="2027-01-12T14:00")["ask"], "asked")     # not lost in silence
        bill = decide(["reminder"], "deadline", "money", days=[{"words": "Monday at 9", "whose": "reminder"}],
                      remind_at="2027-01-11T09:00")
        self.assertEqual(bill["plan"], "reminder:2027-01-11T09:00")
        event = decide(["reminder"], **dentist, remind_at="2027-01-12T14:00", calendar="yes")
        self.assertEqual((event["plan"], event["now"][0]["remind_at"]),
                         ("event:2027-01-12T15:00 reminder:2027-01-12T14:00", "2027-01-12T14:00"))
        earlier = decide(["reminder"], **dentist, remind_at="2027-01-12T11:00", recorded="yes", standing="2027-01-12T13:00")
        self.assertEqual((moves(earlier), earlier["plan"]), (["move_reminder"], "reminder:2027-01-12T11:00"))

    def test_the_hour_the_user_names_in_answer_is_right(self):
        """Tolik's second reading of #133: an hour named in answer went straight to the step, a past one too. Now it is a
        run of its own, wherever an hour is asked for."""
        visit = dict(kind="visit", date="2026-12-23", time="18:00", now="2026-12-23T17:30")
        asked = [decide(["not_forget"], "visit", date="2027-01-12", time="15:00")["then"]["another hour"],
                 decide(["not_forget"], **visit)["then"]["hour"]]
        for request, more in ((["move"], {"standing": "2026-12-24T19:00"}), (["reminder"], {"calendar": "yes"})):
            out = decide(request, **visit, remind_at="2026-12-23T17:00", **more)
            self.assertEqual(out["question"], {"about": "hour"})
            asked.append(out["then"]["hour"])
        self.assertEqual(set(asked), {affair.AT_HOUR})
        again = dict(asked=["reminder"], recorded="yes", days=[{"words": "at a quarter past five", "whose": "reminder"}], **visit)
        for standing, step in (("none", "reminder"), ("2026-12-24T19:00", "move_reminder")):
            at = lambda h: decide(**again, standing=standing, remind_at="2026-12-23T" + h)  # noqa: E731
            self.assertEqual((at("17:15")["now"], at("17:15")["question"]), ([], {"about": "hour"}), step)
            self.assertEqual(moves(at("17:45")), [step])
            self.assertIn(affair.SAY["be_there"], at("18:00")["say"], step)
        self.assertIn("hand the day", run("check", plan="reminder:2027-01-12T09:00", reminder="stood before")["missing"][0]["do"])

    def test_a_no_to_the_row_leaves_the_move(self):
        day = dict(date="2027-01-15", time="10:00", home="health")
        self.assertEqual(decide(**self.MOVE, **day)["ask"], "remind_at")
        day["remind_at"] = "none"
        out = decide(**self.MOVE, **day)
        self.assertEqual((out["question"]["about"], out["say"]), ("record", [affair.SAY["still"]]))
        self.assertEqual(out["then"]["no"]["plan"], "reminder:2027-01-14T20:00")
        out = decide(**self.MOVE, **day, recorded="declined")
        self.assertEqual(out["plan"], "reminder:2027-01-14T20:00")
        self.assertIn(affair.SAY["no_record"], out["say"])
        self.assertEqual(decide(["note"], "visit", "health", "2027-01-15", recorded="declined")["plan"], "question:record")

    def test_the_hour_the_user_chose_moves_with_the_affair(self):
        """The last reading: «remind me half an hour before», then «it's at six» — the reminder came at six."""
        cake = dict(asked=["move"], kind="there", date="2027-01-15", time="18:00", standing="2027-01-15T16:30")
        self.assertEqual(decide(**cake)["ask"], "remind_at")
        self.assertEqual(bare(decide(**cake, remind_at="2027-01-15T17:30")), "change_record reminder:2027-01-15T17:30")
        out = decide(**cake, remind_at="none")
        self.assertEqual(bare(out), "change_record reminder:2027-01-15T18:00")
        self.assertIn(affair.SAY["be_there"], out["say"])

    def test_an_hour_that_is_no_use_is_told(self):
        son = dict(kind="there", date="2026-12-24", time="16:00")
        self.assertIn(affair.SAY["be_there"], decide(["reminder"], **son)["say"])
        self.assertIn(affair.SAY["late"], decide(["reminder"], **son, remind_at="2026-12-24T17:00")["say"])
        self.assertEqual(decide(["reminder"], **{**son, "kind": "errand"})["say"], [])

    def test_two_reminders_and_a_reminder_beside_an_unclear_day(self):
        two = [{"words": "12 January at 15:00", "whose": "affair"}, {"words": "the evening before", "whose": "reminder"},
               {"words": "an hour before", "whose": "reminder"}]
        visit = dict(kind="visit", date="2027-01-12", time="15:00", remind_at="2027-01-12T14:00")
        self.assertEqual(decide(["reminder"], **visit, days=two)["ask"], "days")
        out = decide(["reminder"], days=[DINNER, {"words": "tomorrow at 9", "whose": "reminder"}], remind_at="2026-12-24T09:00")
        self.assertEqual((out["plan"], out["question"]), ("reminder:2026-12-24T09:00", None))
        self.assertTrue(any(DINNER["words"] in s for s in out["say"]))
        out = decide(["not_forget"], days=[DINNER, {"words": "tomorrow at 9", "whose": "reminder"}],
                     remind_at="2026-12-24T09:00")
        self.assertEqual(bare(out), "record:other line reminder:2026-12-24T09:00 question:whose_day")

    def test_one_more_reminder_of_the_platform_s(self):
        """Tolik's reading of #133: «standing» said «none» both of nothing there and of a second one asked for."""
        visit = dict(kind="visit", date="2027-01-12", time="15:00", remind_at="2027-01-12T09:00", second=True)
        self.assertEqual(decide(["reminder"], **visit)["ask"], "standing")
        out = decide(["reminder"], **visit, standing="2027-01-12T14:00")
        self.assertEqual((moves(out), out["plan"]), (["reminder"], "reminder:2027-01-12T09:00"))
        self.assertIn(affair.SAY["stays"], out["say"])
        self.assertEqual(decide(["reminder"], **{**visit, "remind_at": None}, standing="2027-01-12T14:00")["question"],
                         {"about": "hour"})
        self.assertEqual(decide(["reminder"], **visit, standing="none")["plan"], "reminder:2027-01-12T09:00")   # the first

    def test_an_event_s_own_reminder_is_checked_as_any_other(self):
        """Tolik's reading of #133: with a calendar a move handed over the reminder's hour unread, a past one too."""
        late = dict(kind="visit", date="2026-12-23", time="18:00", calendar="yes", now="2026-12-23T17:30")
        for hour, why in (("17:00", "reminder_past"), ("19:00", "after_start")):
            out = decide(["reminder"], **late, remind_at="2026-12-23T" + hour)
            self.assertNotIn("remind_at", next(s for s in out["now"] if s["do"] == "event"))
            self.assertIn(affair.SAY[why], out["say"])
            self.assertEqual(out["question"], {"about": "hour"})
        self.assertIn(affair.SAY["be_there"], decide(["reminder"], **late, remind_at="2026-12-23T18:00")["say"])

    def test_an_event_that_is_the_reminder_rings(self):
        """A live chat, 23.12.2026: «remind me on Monday at 9 and on Tuesday at 9», with a calendar. The events were made,
        check called their own reminders «not asked for», and they were taken off: nothing would have rung."""
        bill = dict(kind="deadline", home="money", calendar="yes", guest="Dana")
        first = decide(["reminder"], **bill, days=[{"words": "Monday at 9", "whose": "reminder"}], remind_at="2026-12-28T09:00")
        at = "2026-12-28T09:00"
        self.assertEqual((first["now"][0]["at"], first["now"][0]["remind_at"], first["now"][0]["guest"]), (at, at, "Dana"))
        self.assertTrue(run("check", plan=first["plan"], event=at, reminder=at)["complete"])
        self.assertEqual(run("check", plan=first["plan"], event=at)["missing"][0]["what"], "reminder")
        self.assertTrue(run("check", plan="event:2027-01-12T15:00", event="2027-01-12T15:00",
                            reminder="2027-01-12T14:30")["complete"])      # the calendar's own custom is no fault
        self.assertFalse(run("check", plan="question:record", reminder="2027-01-12T14:30")["complete"])

    def test_what_stands_at_the_very_hour_is_asked_about(self):
        """A live chat, 23.12.2026: «remind me of the dentist the evening before» — the visit was in both lists, and «standing»
        said «none»: the script would have made it again."""
        visit = dict(kind="visit", date="2027-01-14", time="11:00", remind_at="2027-01-13T20:00", calendar="yes", guest="Dana")
        one = {"title": "Dentist", "at": "2027-01-14T11:00"}
        for seen in ({"that_day": [one]}, {"by_words": [one]}, {"by_words": ["Dentist, 2027-01-14 11:00"]},
                     {"that_day": ["Dentist, 11:00\u201312:00"]}):
            self.assertEqual(decide(["reminder"], **visit, **seen, standing="none")["ask"], "standing", seen)
            self.assertEqual(moves(decide(["reminder"], **visit, **seen, standing="other")), ["event", "read_back"])
            self.assertEqual(decide(["reminder"], **visit, **seen, standing="2027-01-14T11:00")["status"], "rule")
        self.assertIn("event", moves(decide(["reminder"], **visit, that_day=["Swimming, 18:00"], standing="none")))

    def test_a_try_with_no_word_that_it_was_made(self):
        """Tolik's third reading of #133: check said «make it now» of an event that may have been made already (CORE-3)."""
        for key in ("event", "reminder"):
            plan = key + ":2027-01-12T15:00"
            none = run("check", plan=plan, **{key: "none"})["missing"][0]["do"]
            self.assertIn("look whether it is there", none)
            lost = run("check", plan=plan + " question:reminder", **{key: "not read back"})
            self.assertEqual((lost["complete"], lost["missing"], lost["unconfirmed"][0]["what"]), (False, [], key))
            self.assertIn("no second try on your own", lost["unconfirmed"][0]["do"])
            self.assertIn("whether to try again", lost["unconfirmed"][0]["do"])
            self.assertNotIn("unconfirmed", run("check", plan=plan, **{key: "2027-01-12T15:00"}))
        head = SCRIPT.read_text(encoding="utf-8").split('"""')[1]
        self.assertIn("no second try and no\nfurther check", head)       # the first lines say of it what the answer says

    def test_what_the_user_said_of_when_is_not_asked_again(self):
        bill = dict(kind="deadline", home="money", days=[{"words": "Monday at 9", "whose": "reminder"}],
                    remind_at="2026-12-28T09:00")
        out = decide(["not_forget", "reminder"], **bill, calendar="yes", guest="Dana")     # the guest is still asked about
        self.assertEqual((bare(out), out["question"]["missing"]), ("record:money question:event", []))
        self.assertEqual(out["then"]["yes"], affair.EVENT_AGAIN)
        self.assertEqual(bare(decide(["not_forget"], **bill)), "record:money reminder:2026-12-28T09:00")
        self.assertIn("none given", decide(["not_forget"])["then"])

    def test_not_to_forget_with_the_calendar_named_and_none_connected(self):
        out = decide(["calendar", "not_forget"], "visit", date="2027-01-12", time="18:00")
        self.assertEqual(bare(out), "record:other line question:reminder")
        self.assertIn(affair.SAY["no_calendar"], out["say"])

    def test_a_window_keeps_its_end(self):
        thursday = dict(kind="visit", date="2026-12-31", time="08:00",
                        days=[{"words": "Thursday between 8 and 12", "whose": "affair"}])
        out = decide(["note"], **thursday, end="12:00")
        self.assertIn("between 8 and 12", out["now"][0]["note"][0])
        for end in ("12:00", None):
            plan = decide(["note"], **thursday, end=end)["plan"]
            self.assertTrue(run("check", plan=plan, record="read back", line="read back",
                                title="Technician, 31 December, 8–12")["complete"])
        self.assertEqual(decide(["calendar"], **thursday, end="12:00", calendar="yes")["now"][0]["end"], "2026-12-31T12:00")

    def test_a_detail_added_leaves_the_day_in_the_title(self):
        out = decide(["note"], "visit", recorded="yes", standing="none")
        self.assertTrue(run("check", plan=out["plan"], record="read back", title="Dentist, 12 January, 15:00")["complete"])
        self.assertEqual(decide(["note"], "visit", recorded="yes")["ask"], "standing")    # it may still ring

    def test_another_time_zone_s_hour(self):
        out = decide(["note"], date="2027-01-12", time="14:00", recorded="yes", standing="2027-01-12T12:00:00Z")
        self.assertIn("reminder:2027-01-12T14:00", out["plan"])
        out = run("check", plan="reminder:2027-01-12T14:00", reminder="2027-01-12T12:00:00Z")
        self.assertIn("time zone", out["missing"][0]["do"])
        self.assertTrue(run("check", plan="event:2027-01-12T14:00", event="2027-01-12T14:00:00+02:00")["complete"])

    def test_no_calendar_is_never_said_of_one_that_is_there(self):
        out = decide(["affair"], "visit", date="2027-01-12", time="18:00", recorded="yes", standing="none", calendar="yes")
        self.assertNotIn(affair.SAY["no_calendar"], out["say"])
        self.assertEqual(decide(["note"], "errand", "money", "2026-12-22")["say"], [])     # «I paid yesterday»: no noise

    def test_what_is_asked_beside_a_move_is_not_lost(self):
        day = dict(kind="visit", date="2027-01-12", time="10:00", standing="none")
        self.assertEqual(bare(decide(["move", "calendar"], **day, calendar="yes")), "change_record event:2027-01-12T10:00")
        self.assertIn(affair.SAY["no_calendar"], decide(["move", "calendar"], **day)["say"])
        out = decide(["move", "note"], **{**day, "standing": "2027-01-08T08:00"}, recorded="no", remind_at="none")
        self.assertEqual(bare(out), "record:other line reminder:2027-01-11T20:00")
        self.assertEqual(decide(["move", "book"], **day)["ask"], "asked")

    def test_days_on_end_and_separate_ones(self):
        two = [{"words": "from 20 December", "whose": "affair"}, {"words": "to 5 January", "whose": "affair"}]
        self.assertEqual(decide(["calendar"], date="2026-12-20", days=two, calendar="yes")["ask"], "end")
        out = decide(["calendar"], "visit", date="2026-12-20", end="2027-01-05", days=two, calendar="yes")
        self.assertEqual((out["now"][0]["at"], out["now"][0]["end"]), ("2026-12-20", "2027-01-05"))   # it runs still
        out = decide(["note"], "visit", date="2026-12-20", end="2027-01-05", days=two)
        self.assertNotIn(affair.SAY["past"], out["say"])
        self.assertTrue(run("check", plan=out["plan"], record="read back", line="read back",
                            title="Course 20.12–5.01.2027")["complete"])

    def test_no_event_at_a_time_already_past(self):
        for asked in ("calendar", "reminder"):
            out = decide([asked], date="2026-12-22", time="10:00", calendar="yes")
            self.assertEqual((out["now"], out["question"]["about"]), ([], "day"))
            self.assertIn(affair.SAY["past"], out["say"])

    def test_a_reminder_in_the_calendar_asks_its_hour(self):
        out = decide(["calendar", "reminder"], date="2027-01-12", calendar="yes")
        self.assertEqual((out["now"], out["question"]["about"]), ([], "hour"))

    def test_a_span_is_kept_whole(self):
        out = decide(["note"], date="2027-05-05", days=[{"words": "from 5 May", "whose": "affair"},
                                                        {"words": "to 10 May", "whose": "affair"}])     # a note asks no more
        self.assertIn("to 10 May", " ".join(out["now"][0]["note"]))
        self.assertTrue(run("check", plan=out["plan"], record="read back", line="read back",
                            title="Holiday 5\u201310 May")["complete"])

    def test_a_health_row_is_seen_wherever_it_is_offered(self):
        for asked, more in (("book", {}), ("calendar", {}), ("reminder", {"reminders": "no"})):
            out = decide([asked], "visit", "health", "2027-01-12", "10:00", **more)
            self.assertEqual(out["question"]["show"], "the row as it will stand", asked)

    def test_the_forms_an_ai_writes(self):
        day = dict(date="2027-01-12", time="10:00")
        self.assertFalse(decide(["reminder"], **day, repeat="no")["now"][0]["repeat"])
        self.assertNotIn(affair.SAY["guest"], decide(["calendar"], **day, calendar="yes", guest="null")["say"])
        self.assertEqual(decide(["reminder"], date="2026-12-23", time="13:30", now="2026-12-23T12:00+00:00")["now"], [])
        for bad in ([], 5):
            self.assertEqual(decide(bad)["status"], "refuse")
        self.assertEqual(run("check", plan=["record"])["reason"], "unknown_value")


class Check(unittest.TestCase):
    def test_what_stood_before_is_neither_missing_nor_too_much(self):
        self.assertTrue(run("check", plan="reminder:2027-01-11T20:00", record="stood before", line="stood before",
                            reminder="2027-01-11T20:00")["complete"])
        self.assertTrue(run("check", plan="nothing", record="stood before", event="stood before")["complete"])
        self.assertEqual(run("check", plan="record:other line title:", record="stood before", title="x",
                             line="read back")["missing"][0]["what"], "record")
        out = run("check", plan="record:other line title:", record="not read back", line="not read back", title="x")
        self.assertTrue(all("only if it is not there" in m["do"] for m in out["missing"]))
        self.assertFalse(run("check", plan="event:2027-01-12", event="2027-01-12T09:00")["complete"])
        self.assertTrue(run("check", plan="event:2027-01-12T10:00", event="2027-01-12 10:00")["complete"])

    def test_the_line_left_out_in_silence(self):   # X22, X23
        out = run("check", plan="record:other line question:reminder", record="read back", line="none",
                  title="Chess", reminder="none", event="none", question="reminder")
        self.assertFalse(out["complete"])
        self.assertEqual([m["what"] for m in out["missing"]], ["line"])

    def test_a_row_of_its_own_home_gets_no_link(self):   # Z39: the vaccination's row got one, and check was silent
        for home in ("health", "money", "documents"):
            out = decide(["not_forget"], kind="visit", home=home, date="2027-02-16", time="09:50")
            self.assertTrue(any("link" in n for n in out["never"]), home)
            done = dict(record="read back", title="Flu", question="reminder")
            out = run("check", plan="record:%s title:%s question:reminder" % (home, "any"), line="read back", **done)
            self.assertEqual([m["what"] for m in out["too_much"]], ["line"], home)
            for line in ("none", "stood before"):
                self.assertTrue(run("check", plan="record:%s title:any question:reminder" % home, line=line, **done)["complete"])
        self.assertFalse(any("link" in n for n in decide(["affair"], date="2027-02-16")["never"]))

    def test_a_link_the_user_asked_for_is_not_too_much(self):   # «note the loan and keep its link»: the rule's step, not the plan's
        for home in ("health", "money", "documents"):
            done = dict(plan="record:%s title:any" % home, record="read back", title="Loan", question="none")
            self.assertTrue(run("check", line="asked for", **done)["complete"], home)
            for line in ("read back", "not read back"):
                extra = run("check", line=line, **done)["too_much"]
                self.assertEqual([m["what"] for m in extra], ["line"], (home, line))
                for said in ("within its 20 lines → «asked for»", "which affair is over", "no line is taken away without the user's yes"):   # a wish does not lift the limit
                    self.assertIn(said, extra[0]["do"])
        for line in ("stood before", "asked for"):       # the plan's own line is read, never written a second time
            out = run("check", plan="record:other line title:any", record="read back", title="Loan", line=line, question="none")
            self.assertEqual([(m["what"], "only if it is not there" in m["do"]) for m in out["missing"]], [("line", True)], line)
        self.assertEqual(run("check", plan="record:money title:any", record="asked for", title="Loan")["reason"], "unknown_value")

    def test_a_reminder_with_no_record(self):      # X02
        out = run("check", plan="record:other line reminder:2027-01-07T09:40", record="none", line="none",
                  reminder="2027-01-07T09:40", event="none", question="none")
        self.assertEqual([m["what"] for m in out["missing"]], ["record", "line"])

    def test_a_missed_link_is_put_in_and_not_asked_about(self):   # Y07 left it out, Y27 asked again
        out = run("check", plan="record:other line", record="read back", line="none", title="Honey tasting")
        self.assertIn("do not ask", out["missing"][0]["do"])

    def test_a_record_before_the_yes(self):        # X29
        out = run("check", plan="question:planned", record="read back", line="none", question="planned")
        self.assertEqual([m["what"] for m in out["too_much"]], ["record"])

    def test_the_wrong_hour_and_an_event_nobody_asked_for(self):
        out = run("check", plan="record:other line reminder:2027-01-12T18:25", record="read back", line="read back",
                  title="The cake", reminder="2027-01-12T17:30", event="2027-01-12T18:25")
        self.assertEqual(out["missing"][0]["found"], "2027-01-12T17:30")
        self.assertEqual(out["too_much"][0]["what"], "event")

    def test_all_done(self):
        out = run("check", plan="record:other line reminder:2027-01-12T18:25", record="read back", line="read back",
                  title="The cake", reminder="2027-01-12T18:25")
        self.assertEqual((out["complete"], out["missing"], out["too_much"]), (True, [], []))
        self.assertTrue(run("check", plan="nothing")["complete"])

    def test_an_old_day_in_the_title_comes_out(self):    # Y12, the second message
        moved = decide(["move"], date="2027-02-07", time="12:10", standing="none")["plan"]
        ask = lambda title, plan=moved, **k: run("check", plan=plan, record="read back", title=title, **k)  # noqa: E731
        out = ask("Send the invitation to the dinner on 5 February 2027 at 16:30")
        self.assertEqual((out["missing"][0]["what"], out["missing"][0]["found"]), ("title", [5, 16, 30]))
        for title in ("Send the invitation", "Send the invitation on 7 February 2027, 12:10", "Invitation 07.02.27 12:10"):
            self.assertTrue(ask(title)["complete"], title)
        self.assertEqual(ask("Send 2 invitations")["missing"][0]["found"], [2])
        self.assertTrue(ask("Send 2 invitations", numbers="2 — the invitations")["complete"])
        self.assertEqual(ask(None)["missing"][0]["what"], "title")
        kept = decide(["note"], days=[{"words": "19 January 2027", "whose": "other", "of": "the receipt"}])["plan"]
        self.assertTrue(ask("Find the receipt of 19 January 2027", kept, line="read back")["complete"])

    def test_a_bare_true_is_no_reading_back(self):   # the first probe, 23.12.2026
        for key in ("record", "line", "reminder", "event", "question"):
            self.assertEqual(run("check", plan="record:other line", **{key: True})["reason"], "unknown_value", key)

    def test_every_plan_decide_gives_is_read_by_check(self):
        for asked in affair.ORDER[1:]:
            for home in affair.HOMES:
                for cal in ("yes", "none"):
                    plan = decide([asked], "visit", home, "2027-01-12", "10:00", calendar=cal, remind_at="none")["plan"]
                    done = dict((w.split(":", 1) + [""])[:2] for w in plan.split() if w != "nothing")
                    seen = {k: done.get(k) for k in ("reminder", "event", "question")}
                    seen["record"] = "read back" if "record" in done else "none"
                    seen["line"] = "read back" if "line" in done else "none"
                    seen["title"] = "A walk, 12.01.2027, 10:00"
                    seen["asks"] = "A reminder on the {day}th at {hour}?"
                    self.assertTrue(run("check", plan=plan, **seen)["complete"], plan)


HOTPLATE = "\u05e4\u05dc\u05d8\u05d4"          # the seventh run, Q18: a painter's palette, taken for a hot plate


class WordsAndTheHourAsked(unittest.TestCase):
    """The seventh run (memory-files #2557, 8013155667): the user was told of a strange word after the write, or not that it
    was read; a reminder was asked of at the visit's own hour, and check said «complete»."""
    WIPE, MOUSE = {"word": "wipe", "may_be": ["clean"]}, {"word": "mouse", "may_be": ["a computer's", "an animal"]}
    STRANGE = {"word": "mouse", "may_be": ["?"]}
    DAY = dict(date="2027-01-25", time="19:10", what="wipe the mouse", rest=["the"])

    def test_every_word_is_given_what_it_may_be(self):
        self.assertEqual(decide(["affair"], **self.DAY, words=None)["ask"], "words")
        out = decide(["affair"], **self.DAY, words=[self.WIPE])
        self.assertEqual((out["ask"], out["found"]), ("words", ["mouse"]))
        self.assertEqual(decide(["affair"], **{**self.DAY, "rest": ["wipe", "the"]}, words=[self.MOUSE])["status"], "ok")
        self.assertEqual(decide(["affair"], **{**self.DAY, "what": "wipe the hub"}, words=[self.WIPE])["found"], ["hub"])
        for no_list in ({}, {"may_be": None}, {"may_be": "an animal"}, {"may_be": []}):
            self.assertEqual(decide(["affair"], **self.DAY, words=[self.WIPE, {"word": "mouse", **no_list}])["found"], ["mouse"])
        self.assertEqual(decide(["affair"], **self.DAY, words="mouse")["reason"], "unknown_value")
        self.assertEqual(decide(["affair"], **self.DAY, words=[{"may_be": ["x"]}])["reason"], "missing")
        for word in (HOTPLATE, "\u05d4" + HOTPLATE):               # with the letter of «the» before it, and without
            self.assertEqual(decide(["affair"], **{**self.DAY, "what": "\u05d0\u05ea \u05d4" + HOTPLATE}, words=[
                {"word": word, "may_be": ["x"]}])["status"], "ok", word)

    def test_a_word_not_known_or_of_two_readings(self):
        plain = decide(["affair"], **self.DAY, words=[self.WIPE, {"word": "mouse", "may_be": ["a computer's"]}])
        self.assertEqual((moves(plain), "word:" in plain["plan"], "mouse" in " ".join(plain["say"] + plain["never"])),
                         (["record", "line", "read_back"], False, False))
        for odd, told in ((self.MOUSE, False), ({"word": "mouse", "may_be": ["?"]}, True)):
            out = decide(["affair"], **self.DAY, words=[self.WIPE, odd])
            self.assertEqual(moves(out), moves(plain))                      # no step and no question more
            self.assertTrue(any("keywords" in n and "mouse" in n for n in out["never"]))
            self.assertIn("word:mouse", out["plan"].split())
            # the owner, 24.12.2026: no heap of words on every occasion — a word that is only of two readings is written, not talked of
            self.assertEqual(("tells:mouse" in out["plan"].split(), "«mouse»" in out["say"][0]), (told, told))

    def test_a_row_shown_first(self):
        out = decide(["affair"], "visit", "health", **self.DAY, words=[self.WIPE, self.STRANGE])
        self.assertEqual((out["now"], out["plan"]), ([], "question:record tells:mouse"))
        self.assertNotIn("tells:", out["then"]["yes"]["plan"])
        self.assertEqual([m["what"] for m in run("check", plan=out["plan"], question="record")["missing"]], ["tells"])
        self.assertIn("word:mouse", out["then"]["yes"]["plan"])

    def test_the_user_is_told_once(self):
        told = lambda out: "tells:mouse" in out["plan"].split()  # noqa: E731
        words = dict(words=[self.WIPE, self.STRANGE], what="wipe the mouse", rest=["the"])
        self.assertFalse(told(decide(["reminder"], **words)))                                   # only a question for the day: nothing kept yet
        self.assertTrue(told(decide(["reminder"], **words, date="2027-01-25", time="19:10")))
        self.assertTrue(told(decide(["book"], "visit", **words, date="2027-01-25", time="19:10")))      # «Record it as planned?»
        place = decide(["affair"], **words, date="2027-01-25", time="19:10", calendar="yes")      # the calendar or Notion? nothing told yet
        notion = place["then"]["Notion"]
        self.assertEqual((told(place), told(notion), "«mouse»" in notion["say"][0]), (False, True, True))
        yes = decide(["book"], "visit", **words, date="2027-01-25", time="19:10")["then"]["yes"]          # told with the question
        self.assertEqual((told(yes), any("«mouse»" in x for x in yes["say"])), (False, False))
        # a row refused, a reminder at another hour: the word was told of with the row (Tolik, #136)
        again = dict(asked=["reminder"], kind="visit", home="health", **words, date="2027-01-25", time="19:10", remind_at="2027-01-25T12:00",
                     recorded="declined")
        self.assertEqual([told(decide(**again, told=[])), told(decide(**again, told=["mouse"]))], [True, False])
        three = [{"word": w, "may_be": ["?"]} for w in ("Blue Harbor", "Red Peak", "Red Harbor")]        # two names told of do not make a third
        out = decide(["note"], what="Blue Harbor, Red Peak, Red Harbor", words=three, told=["Blue Harbor", "Red Peak"])
        self.assertIn("tells:Red_Harbor", out["plan"].split())
        self.assertTrue(all("«told»" in x for x in (affair.AT_HOUR, affair.EVENT_AGAIN, affair.AGAIN)))
        for later in (dict(asked=["move"], standing="2027-01-24T10:00", remind_at="none"), dict(asked=["note"], recorded="yes", standing="none"),
                      dict(asked=["reminder"], standing="2027-01-25T09:00", second=True, remind_at="2027-01-25T12:00", told=["mouse"])):
            out = decide(**later, **words, date="2027-01-25", time="19:10")
            self.assertEqual((out["status"], told(out)), ("ok", False), later)

    def test_check_asks_where_the_reading_stands(self):
        plan = decide(["affair"], **self.DAY, words=[self.WIPE, self.STRANGE])["plan"]
        done = dict(plan=plan, record="read back", line="read back", title="Wipe the mouse, 25 January 2027, 19:10", question="none",
                    tells="«mouse» I do not know, left as is.")
        self.assertEqual(run("check", **done, reading="none")["holds"], done["tells"])
        long = done["tells"] + " It may be a kind of cheese, or a make of car."       # the owner: no heap of words
        self.assertIn("too long", run("check", **{**done, "tells": long}, reading="none")["missing"][0]["do"])
        for bad in (None, "It stands as you wrote it."):
            self.assertEqual([m["what"] for m in run("check", **{**done, "tells": bad}, reading="none")["missing"]], ["tells"])
        for none in ("none", [], "None", ["none"], {"mouse": "nowhere"}):
            self.assertTrue(run("check", **done, reading=none)["complete"], none)
        self.assertEqual([m["what"] for m in run("check", **done)["missing"]], ["reading"])
        out = run("check", **done, reading=["keywords: rodent"])
        self.assertEqual(out["missing"][0]["found"], ["keywords: rodent"])
        self.assertIn("take it out", out["missing"][0]["do"])
        out = run("check", **{**done, "title": "Wipe the rodent, 25 January 2027, 19:10"}, reading="none")
        self.assertEqual((out["missing"][0]["what"], out["missing"][0]["found"]), ("title", ["mouse"]))
        for own in ("The kitchen", "Rodent"):               # a page that stood before keeps the title the user gave it
            there = decide(["note"], **self.DAY, words=[self.WIPE, self.STRANGE], recorded="yes", standing="none")["plan"]
            self.assertTrue(run("check", plan=there, record="read back", title=own, reading="none")["complete"], (own, there))
        for word in ("106", "\u2615"):
            plan = decide(["affair"], **{**self.DAY, "what": "get " + word, "rest": ["get"]}, numbers="106 \u2014 a form", words=[
                {"word": word, "may_be": ["?"]}])["plan"]
            self.assertTrue(run("check", plan=plan, record="read back", line="read back", title="Get " + word, numbers="106 \u2014 a form",
                                tells=word + " I do not know, left as is", reading="none")["complete"], word)
        two = decide(["affair"], **{**self.DAY, "what": "call Red Barn"}, words=[
            {"word": "call", "may_be": ["phone"]}, {"word": "Red Barn", "may_be": ["?"]}])
        self.assertIn("word:Red_Barn", two["plan"].split())
        for title, tells, left in (("Call Red Barn", "Red Barn I do not know", []), ("Call the barn", "Red Barn I do not know", ["title"]),
                                   ("Call Red Barn", "Barn I do not know", ["tells"]), ("Call Red", "Red I do not know", ["title", "tells"])):
            out = run("check", plan=two["plan"], record="read back", line="read back", title=title, tells=tells, reading="none")
            self.assertEqual([m["what"] for m in out["missing"]], left, title)

    def test_the_hour_of_the_question_is_the_plan_s(self):       # Q39: the plan said 16:40, the question 18:40
        plan = decide(["not_forget"], "visit", date="2027-03-10", time="18:40")["plan"]
        self.assertIn("asks:2027-03-10T16:40", plan.split())
        ask = lambda text, **k: run("check", **{**dict(plan=plan, record="read back", line="read back", title="Juggling",  # noqa: E731
                                                       question="reminder", asks=text), **k})
        # no digit of the AI's own: neither another hour nor another day can stand in it, whatever the language or the way it is written
        for bad in (None, "A reminder?", "A reminder on 10 March at 16:40?", "At 18:40 instead of {hour}?", "At {hour}, or at 18:40?", "On 3 March at {hour}?",
                    "On {day} March?", "At {hour} {place}?", "At {hour"):
            out = ask(bad)
            self.assertEqual(([m["what"] for m in out["missing"]], out["missing"][0]["at"]), (["asks"], "2027-03-10T16:40"), bad)
            self.assertNotIn("end", out)
        for good, end in (("A reminder on {day} March at {hour}, two hours before?", "A reminder on 10 March at 16:40, two hours before?"),
                          ("At {hour}?", "At 16:40?")):
            out = ask(good)
            self.assertEqual((out["complete"], out["end"]), (True, end))
        april = run("check", plan="question:reminder asks:2027-04-06T16:04", question="reminder", asks="On April {day}, {hour}?")
        self.assertEqual(april["end"], "On April 6, 16:04?")
        out = ask("waits")                                           # another affair's question ends the answer
        self.assertEqual((out["complete"], "end" in out), (True, False))
        self.assertEqual([m["what"] for m in ask("At {hour}?", question="none")["missing"]], ["question"])
        lost = run("check", plan="reminder:2027-01-12T15:00 question:reminder asks:2027-01-12T09:00", reminder="not read back")
        self.assertEqual(lost["missing"], [])
        self.assertNotIn("asks:", decide(["not_forget"])["plan"])          # a question for a day offers none


def names_of_every_kind():
    """Names a user may write: words of many scripts, every sign alone, before, inside and after a word, and names made at random."""
    cup, hebrew = "\u2615", "\u05dc\u05de\u05d3\u05e8\u05d9\u05da"
    out = ["Nova", "Cafe North", "Hush Hush", "Red Barn", "106", "Room 106", "a_b", "%5F", "%7C", "%25", "none", "nothing", "word:x", "tells:y", "{hour}",
           "...", "\u2014", "Dr. Levi", "O'Neil", "O\u2019Neil", "\u05e6\u05d4\"\u05dc", cup, cup + cup, "Get " + cup, "\U0001f44d\U0001f3fd",
           "\U0001f468\u200d\U0001f469", hebrew, hebrew + " " + hebrew, "\u0411\u0435\u0433\u0435\u043c\u043e\u0442\u0430", "caf\u00e9", "I\u0307x",
           "\u0939\u093f\u0928", "\u0646\u0648\u0641\u0627", "The Old House of the Seven Winds by the Bridge over the River"]
    for c in string.punctuation + "\u2116\u20aa\u00b0\u2122\u05f4\u00ab\u201c\u2026\u00b7":
        out += [c, c + c, c + "Q", "Q" + c, "Q" + c + "Z", "Q " + c + " Z"]
    dice = random.Random(136)
    letters = "QZxk7" + "\u05d0\u05d1\u0436\u0639" + string.punctuation + "  " + cup + "\u20ac\u0301"
    out += ["".join(dice.choice(letters) for _ in range(dice.randint(1, 9))) for _ in range(300)]
    return list(dict.fromkeys(n for n in map(affair.plain, out) if n and not unicodedata.combining(n[0])))


def damaged(name):
    """The name as it must not come back: a letter or a sign of it lost, changed, moved, added, its words joined, parted or dropped."""
    other = "w" if "w" not in name else "j"
    out = [other + name, name + other, "#" + name, name + "+"]
    out += [x for c in "-/.'&@#%*+\\_\u2010\u2013\u2019\u00b7" for x in (name + c + other, other + c + name)]        # joined to a word by any sign that joins
    out += ["." + name] * any(c.isalnum() for c in name)          # «.NET» is no «NET»
    for i, c in enumerate(name):
        out += [name[:i] + name[i + 1:], name[:i] + other + name[i + 1:], name[:i] + "+" * (c != "+") + "=" * (c == "+") + name[i + 1:],
                name[:i] + c.swapcase() + name[i + 1:] if len(c.swapcase()) == 1 else ""]
        out += [name[:i] + other + name[i:], name[:i] + " " + name[i:]] if i else []
        out += [name[:i] + name[i + 1] + c + name[i + 2:]] if i + 1 < len(name) else []
    out += [" ".join(w) for n in range(len(name.split())) for w in itertools.combinations(name.split(), n)]
    return [x for x in dict.fromkeys(map(affair.plain, out)) if x != name]


class ANameStandsAsWritten(unittest.TestCase):
    """The property, not the cases (Tolik's fifth reading of memory-engine #136; memory-files #2573): a name of the user's that is not
    known, or reads two ways, goes from decide to check and stands in the title and in the answer letter for letter. Four readings in
    a row each found one more name that broke it, while every fix had closed only the name just found."""
    NAMES = names_of_every_kind()

    def plan(self, *names, told=None, what=None, may=("?",), **more):
        what = what or "get " + ", ".join(names)
        return decide(["note"], what=what, words=[{"word": n, "may_be": list(may)} for n in names], rest=["get"], numbers=what, told=told, **more)

    def lacks(self, plan, title, tells, **more):
        out = run("check", **{**dict(plan=plan, record="read back", line="read back", title=title, tells=tells, reading="none", numbers=title), **more})
        return [m["what"] for m in out["missing"]]

    def test_there_are_enough_names(self):
        self.assertGreater(len(self.NAMES), 400)
        self.assertGreater(sum(len(damaged(n)) for n in self.NAMES), 10000)

    def test_the_user_s_own_words_always_pass(self):
        """No dead end: whatever the name, the user's words as the title and one short phrase on it are a complete answer."""
        for name in self.NAMES:
            out = self.plan(name)
            self.assertEqual(out["status"], "ok", (name, out))
            self.assertEqual(self.lacks(out["plan"], "get " + name, "\u00ab%s\u00bb \u2014 I don't know it, left as written." % name), [], name)
            self.assertEqual(self.lacks(out["plan"], "Get (" + name + "), 5 May", name + ": not known, left as written"), [], name)

    def test_nothing_of_a_name_is_lost_or_changed(self):
        """No loss: whatever is done to the name, the title, the phrase and «told» do not take the one for the other."""
        for name in self.NAMES:
            plan = self.plan(name)["plan"]
            for bad in damaged(name):
                self.assertEqual(self.lacks(plan, "get " + bad, bad + " is not known, left"), ["title", "tells"], (name, bad))

    def test_told_is_of_that_name_alone(self):
        for name in self.NAMES:
            for told, silent in (([name], True), (damaged(name) + [name + " Annex", "Annex " + name], False)):
                self.assertEqual(not any(w.startswith("tells:") for w in self.plan(name, told=told)["plan"].split()), silent, name)

    def test_the_plan_line_gives_the_names_back(self):
        dice = random.Random(7)
        wild = [affair.plain("".join(chr(dice.choice((dice.randint(32, 126), dice.randint(160, 0xd7ff), dice.randint(0x1f300, 0x1faff))))
                                     for _ in range(dice.randint(1, 12)))) for _ in range(3000)]
        names = self.NAMES + [w for w in wild if w]
        for some in [[n] for n in names] + [dice.sample(names, 3) for _ in range(500)]:
            line = affair.packed(some)
            self.assertEqual((affair.unpacked(line), line.split()), (some, [line]))
        for text in names:
            self.assertEqual(affair.plain(text), text)

    def test_what_the_eye_cannot_see_is_no_change(self):
        for name, same in (("caf\u00e9", "cafe\u0301"), ("Red Barn", "Red\u00a0 Barn"), ("Red Barn", "\u200fRed Barn\u200e"), ("\u2615", "\u2615\ufe0f")):
            for one, other in ((name, same), (same, name)):
                self.assertEqual(self.lacks(self.plan(one)["plan"], "get " + other, other + " is not known"), [], (one, other))
                self.assertNotIn("tells:", self.plan(one, told=[other])["plan"])
        self.assertEqual(self.plan("\u200f", what="get it")["ask"], "words")
        # and what it can see is one, a look-alike too
        for one, other in (("nova", "Nova"), ("Q\u00b2", "Q2"), ("\uff31", "Q"), ("\u2116 5", "No 5"), ("cafe", "caf\u00e9"), ("\u2026", "...")):
            for name, bad in ((one, other), (other, one)):
                self.assertEqual(self.lacks(self.plan(name)["plan"], "get " + bad, bad + " is not known"), ["title", "tells"], (name, bad))

    def test_a_name_ends_where_a_word_ends(self):
        """In whatever way a language or a hand sets it off: in any quotes, whatever ending is glued to them, before any mark of the sentence."""
        glued = [a + "%s" + b + tail for a, b in ("\u00ab\u00bb", "\u201c\u201d", "\u201e\u201c", "\u201e\u201d", "\u2018\u2019", "\u2039\u203a", "\u300c\u300d", "()", "[]", "\"\"", "''", "``")
                 for tail in ("", "a", "-t", "'y\u0131", "\u05d1", "\uac00", "\uff0c\u7167", ".")] + ["**%s**", "**%s**-a"]
        glued += ["%s" + c for c in (".", ",", "!", "?", ";", ":", "\u2026", "\u2014left", "\u2026left", "!left", ";left", "(left)", "\uff0c\u7167", "\u3002", "\u060c", "\u061f", " \u2013 left")]
        glued += [c + "%s" for c in ("\u2014", "(", "\u00bf", "\u00ab", "left\u2014", "left (", "\u53bb\u201c", "\u660e\u65e5\u3001")]
        for name in ("Nova", "Cafe North", "C#", "AC/DC", "Nova-2", "\u0425\u0430\u0448", "\u05e0\u05d5\u05d1\u05d4", "\ub178\ubc14", "\uff2e\uff2f"):
            plan = self.plan(name)["plan"]
            for frame in glued:
                text = "it " + frame % name + " as is"
                self.assertEqual(self.lacks(plan, text, text), [], (name, frame))
        for name, text in (("10", "at 10:30"), ("10", "10,5 of it"), ("30", "at 10:30")):
            self.assertEqual(self.lacks(self.plan(name)["plan"], text, text), ["title", "tells"], text)

    def test_every_sign_there_is(self):
        """Every sign of punctuation, every symbol of the first plane and one in sixteen past it: between two letters it either ends the word, or makes one of the two: the same for the name and for the count, on both sides, in any
        width, and one that joins by its very name never ends it."""
        joins = ("SOLIDUS", "HYPHEN", "MIDDLE DOT", "AMPERSAND", "APOSTROPHE", "NUMBER SIGN", "PERCENT", "COMMERCIAL AT", "ASTERISK", "PLUS SIGN", "MINUS", "LOW LINE", "TILDE", "EN DASH", "DOLLAR", "EQUALS")
        plan, ended, joined = self.plan("Nova")["plan"], 0, 0
        for c in (chr(n) for n in itertools.chain(range(0x21, 0xd800), range(0xe000, 0x110000))):
            if ord(c) > 0xffff and unicodedata.category(c)[0] == "S" and ord(c) % 16 or unicodedata.category(c)[0] not in "PS" or affair.plain(c) != c or not unicodedata.name(c, ""):
                continue
            end = affair.ends(c, "w", "a")
            ended, joined = ended + end, joined + (not end)
            if any(w in unicodedata.name(c) for w in joins):
                self.assertFalse(end, (c, unicodedata.name(c)))
            narrow = unicodedata.normalize("NFKC", c)
            if len(narrow) == 1:
                self.assertEqual(affair.ends(narrow, "w", "a"), end, (c, narrow))
            self.assertEqual(affair.length("a" + c + "b"), 1 + end, c)
            for text, stands in (("get Nova" + c + "w", end), ("get w" + c + "Nova", affair.ends(c, "w", "N", True))):
                self.assertEqual(self.lacks(plan, text, text), [] if stands else ["title", "tells"], (c, text))
                handed = decide(["note"], what=text, words=[{"word": "Nova", "may_be": ["?"]}], rest=["get", "w"])["status"]
                self.assertEqual(handed, "ok" if stands else "ask", (c, text))
        self.assertGreater(min(ended, joined), 60)

    def test_the_hour_goes_beside_the_name_never_into_it(self):
        """From decide to check, on every branch that offers an hour, a record made now or not: the question given back holds the name as the user
        wrote it and the hour in its places alone; where the two cannot be told apart nothing is given back."""
        given = refused = 0
        names = ["{hour}", "{day}", "{hour} {day}", "Cafe {hour}", "{{hour}}", "{{hour}", "{{{day}}}", "{x}", "{", "}", "16:40", "Hush 90", "Nova"]
        texts = ("Of {n} at {h} on {d} December?", "At {h}, of {n}?", "At {h} on {d} December: {n}?", "Of {n}?", "Of {n} at 18:40?", "Of {n} at {h}, not 18:40?", "At {h}?", "On {d} December at {h}?")
        for name, asked, may, quotes, text in itertools.product(names, ("not_forget", "reminder"), (["?"], ["a", "b"], ["one"]), ("%s", "\u00ab%s\u00bb"), texts):
            what = "see " + name
            out = decide([asked], "visit", what=what, words=[{"word": name, "may_be": may}], rest=["see"], numbers=what, date="2026-12-28", time="15:05",
                         remind_at="none" if asked == "reminder" else None)
            offer = next(b for b in branches(out) if b["question"] and "at" in b["question"])
            hour, day = offer["question"].get("places", ["{hour}", "{day}"])
            self.assertFalse(hour in what or day in what, (name, hour))
            said = text.replace("{n}", "\0").replace("{h}", hour).replace("{d}", day)
            done = dict(record="read back", line="read back", title=what) if "record:" in offer["plan"] else {}
            got = run("check", plan=offer["plan"], **done, numbers=what, reading="none", tells=name + " is not known", question="reminder", asks=said.replace("\0", quotes % name))
            right = said.replace(hour, "13:05").replace(day, "28").replace("\0", quotes % name)
            if got.get("end") is None:
                refused += 1
                self.assertFalse("{n}" not in text and "18:40" not in text, (name, text, got))         # one with no name in it always passes
            else:
                given += 1
                self.assertEqual((got["end"], hour in said, "18:40" in text), (right, True, False), (name, text, offer["plan"]))
        self.assertGreater(min(given, refused), 300)

    def test_an_unconfirmed_reminder_hides_nothing(self):
        """What the answer is given to hold is never what check would refuse, whatever else is not seen or not done."""
        for name in ("Nova", "AC|DC", "\u2615"):
            for plan, seen in (("record:other line title:any reminder:2026-12-28T15:00 tells:%s word:%s", dict(reminder="not read back")),
                               ("reminder:2026-12-28T15:00 tells:%s word:%s", dict(reminder="not read back", record="none", line="none")),
                               ("record:other line title:any event:2026-12-28T15:00 question:reminder asks:2026-12-28T13:00 tells:%s word:%s", dict(event="not read back"))):
                plan = plan % ((affair.packed([name]),) * 2)
                for said in damaged(name)[:9] + ["", None, name + " and so on" * 9]:
                    out = run("check", plan=plan, title="get " + name, tells=said, reading="none", **{**dict(record="read back", line="read back"), **seen})
                    self.assertEqual(([m["what"] for m in out["missing"]], "holds" in out, len(out["unconfirmed"])), (["tells"], False, 1), (plan, said))
                out = run("check", plan=plan, title="get " + name, tells=name + " I do not know", reading="none", **{**dict(record="read back", line="read back"), **seen})
                self.assertEqual((out["missing"], out["holds"]), ([], name + " I do not know"), plan)

    def test_every_word_of_the_affair_is_named(self):
        """A word the AI leaves out is asked about, in any script; one it named is not, however the sentence is written."""
        sentences = (("\u7ed9\u5c0f\u660e\u8fd8\u4e66", "\u7ed9 \u5c0f\u660e \u8fd8 \u4e66"), ("\u4e70\u7968\u53bb\u5317\u4eac", "\u4e70 \u7968 \u53bb \u5317\u4eac"), ("\u725b\u4e73\u3092\u8cb7\u3046", "\u725b\u4e73 \u8cb7\u3046"),
                     ("\u5bb6\u8cc3\u3092\u6255\u3046", "\u5bb6\u8cc3 \u6255\u3046"), ("\u0e0b\u0e37\u0e49\u0e2d\u0e19\u0e21", "\u0e0b\u0e37\u0e49\u0e2d \u0e19\u0e21"), ("\u0928\u094b\u0935\u093e \u0916\u0930\u0940\u0926\u094b", "\u0928\u094b\u0935\u093e \u0916\u0930\u0940\u0926\u094b"),
                     ("get Hub keys", "get Hub keys"), ("\u043a\u0443\u043f\u0438\u0442\u044c \u0425\u0430\u0448", "\u043a\u0443\u043f\u0438\u0442\u044c \u0425\u0430\u0448"), ("\ub178\ubc14\ub97c \uc0ac\ub2e4", "\ub178\ubc14 \uc0ac\ub2e4"))
        for what, named in sentences:
            words = [{"word": w, "may_be": ["x"]} for w in named.split()]
            self.assertEqual(decide(["note"], what=what, words=words)["status"], "ok", what)
            self.assertEqual(decide(["note"], what=what, words=[])["ask"], "words", what)
        for what, given, left in (("get Hub keys", ["get", "keys"], ["hub"]), ("\u0928\u094b\u0935\u093e \u0916\u0930\u0940\u0926\u094b", ["\u0916\u0930\u0940\u0926\u094b"], ["\u0928\u094b\u0935\u093e"]),
                                  ("\u4e70\u8bfa\u74e6\u514b\u660e", ["\u4e70"], ["\u8bfa\u74e6\u514b\u660e"]), ("\u4e70\u8bfa\u74e6\u514b", ["\u4e70"], ["\u8bfa\u74e6\u514b"]),
                                  ("\u4e70\u8bfa\u4e70\u514b", ["\u4e70"], ["\u8bfa\u4e70\u514b"]),
                                  ("\u4e70\u732b, \u8bfa\u4e70\u514b", ["\u4e70", "\u732b"], ["\u8bfa\u4e70\u514b"])):
            self.assertEqual(decide(["note"], what=what, words=[], rest=given)["found"], left, what)

    def test_a_number_in_a_name_is_the_name_s(self):
        for name in ("Hush 90", "106", "\u0425\u0430\u0431-24", "7Up"):
            plan = "record:other line title:0,12,15,26,28,2026/12 question:reminder asks:2026-12-28T13:00 tells:%s word:%s" % ((affair.packed([name]),) * 2)
            done = dict(plan=plan, record="read back", line="read back", title="get " + name, tells=name + " I do not know", reading="none", question="reminder")
            out = run("check", **done, asks="A reminder of %s on {day} December at {hour}?" % name)
            self.assertEqual((out["complete"], out.get("end")), (True, "A reminder of %s on 28 December at 13:00?" % name), out)
            for title, asks, lacks in ((name + " at 18:40", "At {hour}?", "title"), (name, "%s at 18:40, not {hour}?" % name, "asks")):
                self.assertEqual([m["what"] for m in run("check", **{**done, "title": title}, asks=asks)["missing"]], [lacks], (title, asks))

    def test_told_goes_with_every_new_run(self):
        """Wherever an answer says «decide again», it says to take «told» along: the user may have heard of the word in it."""
        seen = 0
        for asked, kind, home, day, at in itertools.product((["note"], ["reminder"], ["note", "reminder"], ["not_forget"], ["affair"], ["book"], ["calendar"]), affair.KINDS,
                                                            affair.HOMES, (None, "2027-01-25"), (None, "19:10")):
            out = decide(asked, kind, home, day, at, what="get Nova", rest=["get"], words=[{"word": "Nova", "may_be": ["?"]}])
            for text in [t for b in (branches(out) if out["status"] == "ok" else []) for t in b["then"].values() if isinstance(t, str) and "decide again" in t]:
                self.assertIn("«told»", text)
                seen += 1
        self.assertGreater(seen, 100)

    def test_scripts_without_spaces(self):                     # \u5c0f\u660e stands between other letters of its script, and that is how it is written
        name, what = "\u5c0f\u660e", "\u7ed9\u5c0f\u660e\u6253\u7535\u8bdd"
        out = decide(["note"], what=what, words=[{"word": name, "may_be": ["?"]}], rest=[what])
        self.assertEqual(self.lacks(out["plan"], what, name + "\uff1f"), [])
        self.assertEqual(self.lacks(out["plan"], what.replace(name, name[0]), name[1]), ["title", "tells"])
        self.assertEqual(self.lacks(out["plan"], what, name + "\u6211" * 24), [])                 # twelve words are about so many letters
        self.assertEqual(self.lacks(out["plan"], what, name + "\u6211" * 26), ["tells"])

    def test_a_word_stands_in_what_as_it_is_handed(self):
        """So the check never wants a title the user's own words do not give."""
        for what, word, whole in (("bring it to Novagate", "Nova", "Novagate"), ("call Nova's owner", "Nova", "Nova's"), ("get C++", "C", "C++"),
                                  ("\u05e9\u05dc\u05d7 \u05dc\u05de\u05d3\u05e8\u05d9\u05da", "\u05de\u05d3\u05e8\u05d9\u05da", "\u05dc\u05de\u05d3\u05e8\u05d9\u05da")):
            rest = [w for w in what.split() if w != whole]
            for may in (["?"], ["a", "b"]):
                ask = decide(["note"], what=what, words=[{"word": word, "may_be": may}], rest=rest)
                self.assertEqual((ask["status"], ask["found"]), ("ask", [word]), what)
                self.assertEqual(decide(["note"], what=what, words=[{"word": whole, "may_be": may}], rest=rest)["status"], "ok", what)
            self.assertEqual(decide(["note"], what=what, words=[{"word": word, "may_be": ["known"]}], rest=rest)["status"], "ok", what)
        twice = [{"word": w, "may_be": ["?"]} for w in ("Red Barn", "Barn")]
        self.assertEqual(decide(["note"], what="get Red Barn", words=twice, rest=["get"])["found"], ["Barn"])

    def test_each_name_has_a_place_of_its_own(self):
        for some in (["Red Barn", "Barn"], ["Barn", "Red Barn"], ["Hush", "Hush"], ["Hush"] * 10, ["C", "C++"], ["Blue Harbor", "Red Peak", "Red Harbor"], ["a b", "b c", "a"]):
            plan, all_of_them = self.plan(*some)["plan"], ", ".join(some)
            self.assertEqual(self.lacks(plan, "get " + all_of_them, all_of_them + ": not known"), [], some)
            for i in range(len(some)):
                fewer = ", ".join(some[:i] + some[i + 1:])
                self.assertEqual(self.lacks(plan, "get " + fewer, fewer + ": not known"), ["title", "tells"], (some, i))

    def test_the_limit_counts_the_explanation_alone(self):
        dice = random.Random(12)
        for _ in range(400):                             # twelve words however they are set apart, and a thirteenth
            words = [dice.choice(("I", "don't", "know", "it", "follow-up", "e-mail", "a/b", "\u043d\u0435", "\u05dc\u05d0")) for _ in range(13)]
            text = "".join(w + dice.choice((" ", ", ", "; ", ";", ",", "\u2014", " \u2014 ", "\u2026", "!", "? ", " (", ") ", "\u060c")) for w in words[:12])
            self.assertEqual(affair.length(text), 12, text)
            self.assertEqual([self.lacks(self.plan("Nova")["plan"], "get Nova", "\u00abNova\u00bb " + x) for x in (text, text + words[12])], [[], ["tells"]], text)
        words = "I don't know it, I'll leave it as written in your follow-up -- e-mail me".split()          # as a person counts them
        twelve = [w for w in words if w != "--"][:12]
        self.assertEqual(len(twelve), 12)
        for some in [[n] for n in self.NAMES] + [["Red Barn", "Barn"], ["Hush", "Hush"], ["Blue Harbor", "Red Peak", "Red Harbor"]]:
            plan, title, said = self.plan(*some)["plan"], "get " + ", ".join(some), ", ".join("\u00ab%s\u00bb" % n for n in some)
            full = " ".join(twelve + ["and"] * 4 * (len(some) - 1))
            self.assertEqual(self.lacks(plan, title, said + " \u2014 " + full), [], some)
            self.assertEqual(self.lacks(plan, title, said + " \u2014 " + full + " more"), ["tells"], some)

    def test_told_once_whatever_stands_already(self):
        """Along every way through an answer the word is told of once, where its record is made or shown; what decides is «told» alone, name by
        name: a reminder that stands proves nothing."""
        tells = lambda out: "tells:Nova" in out["plan"].split()  # noqa: E731

        def ways(out):
            after = [w for b in out["then"].values() if isinstance(b, dict) for w in ways(b)]
            return [[out] + w for w in after] or [[out]]
        seen = 0
        for asked, kind, home, cal, stands, recorded, at in itertools.product(
                ("note", "affair", "reminder", "not_forget", "calendar", "book"), affair.KINDS, affair.HOMES, ("none", "yes"), ("none", "2027-01-24T10:00"),
                (None, "yes", "declined"), (None, "19:10")):
            more = dict(date="2027-01-25", time=at, calendar=cal, standing=stands, recorded=recorded, what="get Nova", rest=["get"],
                        words=[{"word": "Nova", "may_be": ["?"]}])
            out = decide([asked], kind, home, **more, told=[])
            if out["status"] != "ok":
                continue
            for way in ways(out):
                shown = [b for b in way if any(s["do"] in affair.WRITES for s in b["now"]) or (b["question"] or {}).get("show")]
                self.assertEqual(sum(map(tells, way)), 1 if shown else 0, (asked, more))
                seen += len(way) > 1
            again = decide([asked], kind, home, **more, told=["Nova"])
            self.assertFalse(any(map(tells, branches(again))), more)
            unasked = decide([asked], kind, home, **more)            # «told» left out: a record had its own answer, of anything else it is asked, not guessed
            if recorded == "yes":
                self.assertFalse(any(map(tells, branches(unasked))), more)
            self.assertEqual(unasked.get("ask"), "told" if (stands != "none" or recorded == "declined") and recorded != "yes" else None, (asked, more))
        self.assertGreater(seen, 100)


class TheRuleAndTheScript(unittest.TestCase):
    """The rule is the same choice for an AI that runs no script (ChatGPT, Grok): the two must not part."""
    NOTION = " ".join((SCRIPT.parents[1] / "rules" / "notion.md").read_text(encoding="utf-8").split())
    PASSAGES = NOTION[NOTION.index("- Write. The user asks"):NOTION.index("- One line at a time: add, replace")]
    READ_TOGETHER = "b94372d9b92ae272"

    def test_what_the_script_does_stands_in_the_rule(self):
        for said, done in {
            "say it is not booked yet, and ask only whether to record it as planned":
                bare(decide(["book"], "visit", date="2027-01-12", time="10:00")) == "question:planned",
            "a place named — the calendar → an event":
                decide(["calendar"], date="2027-01-12", time="10:00", calendar="yes")["plan"] == "event:2027-01-12T10:00",
            "a reminder asked for → CORE-3's one-time reminder, only where it has none the record, said to remind nobody": (
                decide(["reminder"], date="2027-01-12", time="10:00")["plan"],
                decide(["reminder"], date="2027-01-12", time="10:00", reminders="no")["plan"]) == (
                    "reminder:2027-01-12T10:00", "question:record"),
            "any other event → its record, never a reminder in its place; a record not asked for too is only offered":
                decide(["calendar"], date="2027-01-12", time="10:00")["plan"] == "question:record",
            "one question, the calendar or a record in Notion":
                decide(["affair"], date="2027-01-12", time="10:00", calendar="yes")["plan"] == "question:place",
            "no calendar (say so), no hour, or a time already past → a record": {
                bare(decide(["affair"], date="2027-01-12", time="10:00")),
                bare(decide(["affair"], date="2027-01-12", calendar="yes")),
                bare(decide(["affair"], date="2026-12-01", time="10:00", calendar="yes"))} == {"record:other line"},
            "Both asked → both": (bare(decide(["note", "reminder"], date="2027-01-12", time="10:00")),
                                  bare(decide(["note", "calendar"], date="2027-01-12", time="10:00", calendar="yes"))) == (
                "record:other line reminder:2027-01-12T10:00", "record:other line event:2027-01-12T10:00"),
            "a medical event, past or to come, in `health-records`":
                decide(["affair"], "visit", "health", "2027-01-12", "10:00")["plan"] == "question:record",
            "an errand with its day and hour named → the reminder, set for that hour":
                bare(decide(["not_forget"], date="2027-01-12", time="10:00")).endswith("reminder:2027-01-12T10:00"),
            "at an hour you propose — a visit's or a deadline's own is too late": all(
                decide(["not_forget"], k, date="2027-01-12", time="18:00")["question"]["at"] < "2027-01-12T18:00"
                for k in ("visit", "deadline")),
            "the day asked where none is named": decide(["not_forget"])["question"]["about"] == "day",
            "the answer's one question is whose day it is, both readings in it":
                len(decide(["note"], days=[DINNER])["question"]["readings"]) == 2,
            "written with no date, that day kept there as not settled":
                "not settled" in decide(["note"], days=[DINNER])["now"][0]["note"][0],
            "never the record's `date` or `due`: kept in its title, its note or on its own page, and said in a few words "
            "how you took it":
                any("the dinner" in s for s in decide(["note"], days=[{**DINNER, "whose": "other"}])["say"]),
            "a visit's or a deadline's own being no such hour: none named → asked as in «Not to forget»": (
                decide(["reminder"], "visit", date="2027-01-12", time="18:00", remind_at="none")["question"]["at"],
                decide(["reminder"], "visit", date="2027-01-12", time="18:00")["ask"]) == ("2027-01-12T16:00", "remind_at"),
            "one more reminder asked for goes beside it": moves(decide(
                ["reminder"], "visit", date="2027-01-12", time="10:00", remind_at="2027-01-12T08:00", second=True,
                standing="2027-01-12T09:00")) == ["reminder"],
            "in the same event where there is one, at its start at the latest; a later one → an event of its own (CAL-1), with "
            "no second invitation to a guest the first one has": decide(
                ["reminder"], date="2027-01-12", time="10:00", second=True, standing="2027-01-12T10:00",
                calendar="yes")["status"] == "rule",
            "make no event of it before the user has said whether there is one": decide(
                ["calendar"], date="2027-01-12", time="10:00", calendar="yes", standing="unknown")["status"] == "rule",
            "Neither a record of it, nor an event, nor a reminder found → «Write», as for a new affair": (
                decide(["move"], date="2027-01-12", time="10:00", recorded="no", standing="none")["ask"],
                bare(decide(["move"], date="2027-01-12", time="10:00", recorded="no", standing="2027-01-08T10:00",
                            remind_at="none"))) == ("asked", "reminder:2027-01-12T10:00"),
            "at the hour the user chose for it counted again («an hour before»)": decide(
                ["move"], date="2027-01-12", time="10:00", standing="2027-01-08T09:00")["ask"] == "remind_at",
            "With no move, what stands stays at its hour, and its day and hour are said": "reminder_stands" in moves(
                decide(["note"], date="2027-01-12", time="10:00", recorded="yes", standing="2027-01-11T10:00")),
            "what stands for it is put right, never a second one": moves(
                decide(["move"], date="2027-01-12", time="10:00", standing="2027-01-08T10:00", remind_at="none")) == [
                    "change_record", "read_back", "move_reminder"],
            "with «remind me» beside it too": bare(decide(["reminder", "not_forget"], date="2027-01-12", time="10:00")) ==
                "record:other line reminder:2027-01-12T10:00",
            "no reading of yours is written anywhere, the keywords included": "keywords" in decide(
                ["affair"], what="wipe it", words=[{"word": "wipe", "may_be": ["clean", "steal"]}])["never"][0],
            "That you do not know it is said once, in a few words of the answer that first writes it": "only once" in decide(
                ["affair"], what="wipe it", words=[{"word": "wipe", "may_be": ["?"]}])["say"][0],
            "of one that reads two ways nothing is said": "wipe" not in " ".join(decide(
                ["affair"], what="wipe it", words=[{"word": "wipe", "may_be": ["clean", "steal"]}])["say"]),
            "the record first, then one question which affair is over":
                bare(decide(["note"], line="full")) == "record:other question:full",
        }.items():
            with self.subTest(said):
                self.assertIn(said, self.NOTION)
                self.assertTrue(done)

    def test_a_change_of_the_rule_is_read_against_the_script(self):
        """NOTION-14 from «Write» to «Not to forget» changed? Read decide() against the new words, then the sum here."""
        self.assertEqual(hashlib.sha256(self.PASSAGES.encode()).hexdigest()[:16], self.READ_TOGETHER)


class CommandLine(unittest.TestCase):
    def test_the_first_lines_hold_every_field(self):
        head = "\n".join(SCRIPT.read_text(encoding="utf-8").split("\n")[:104])
        self.assertIn('from __future__', head)   # SKILL.md sends the AI to these lines alone

    def test_a_heredoc(self):
        data = {"what": "pick up the cake", "words": [{"word": "pick up", "may_be": ["x"]}, {"word": "cake", "may_be": ["x"]}], "rest": ["the"],
                "asked": ["not_forget"], "kind": "there", "home": "other",
                "date": "2099-01-12", "time": "18:25", "days": [{"words": "12 January 2099 at 18:25", "whose": "affair"}],
                "calendar": "none", "reminders": "yes", "tz": "Asia/Jerusalem"}
        out = subprocess.run([sys.executable, str(SCRIPT), "decide", "-"], input=json.dumps(data),
                             capture_output=True, text=True, check=True).stdout
        self.assertEqual(bare(json.loads(out)), "record:other line reminder:2099-01-12T18:25")


if __name__ == "__main__":
    unittest.main()
