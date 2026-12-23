"""The affair module: what goes where, and what an answer left undone. The messages are those of the fifth
run of the affairs map (memory-files #2280, X01 to X39), which no longer serve as an exam."""
import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

from engine.scripts import affair

SCRIPT = Path(affair.__file__)
NOW = "2026-12-23T12:00"


def run(command, **data):
    return affair.run(command, data)


def decide(asked, kind="errand", home="other", date=None, time=None, **more):
    data = {"what": "x", "asked": asked, "kind": kind, "home": home, "date": date, "time": time,
            "days": [{"words": "%s %s" % (date or "", time or ""), "whose": "affair"}] if date or time else [],
            "calendar": "none", "reminders": "yes", "tz": "Asia/Jerusalem", "now": NOW,
            "recorded": "yes" if "move" in str(asked) else None,
            "standing": "none" if more.get("calendar") == "yes" else None,      # looked at, and nothing of it there
            "that_day": [] if more.get("calendar") == "yes" else None,
            "by_words": [] if more.get("calendar") == "yes" else None}
    return run("decide", **{**data, **more})


def bare(out):
    """The plan without what a title may hold."""
    return " ".join(w for w in out["plan"].split() if not w.startswith("title:"))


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
            self.assertEqual(decide(["note"], what=what)["ask"], "numbers", what)
        self.assertEqual(decide(["note"], what="buy 3 bulbs", numbers="3 — the bulbs")["status"], "ok")
        self.assertEqual(decide(["note"], what="find the receipt of 19 January",
                                days=[{"words": "19 January", "whose": "other", "of": "the receipt"}])["status"], "ok")
        self.assertEqual(decide(["note"], what="buy 3 bulbs", date="2027-02-05")["status"], "ok")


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
                            question="reminder")["complete"])
        self.assertEqual(decide(["not_forget"], date="2027-05-05", days=[])["ask"], "days")

    def test_an_answer_is_not_asked_for_again(self):
        out = decide(["not_forget"], "visit", "health", "2027-01-12", "10:00", recorded="declined")
        self.assertEqual(out["plan"], "question:reminder")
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
                    self.assertTrue(run("check", plan=plan, **seen)["complete"], plan)


class TheRuleAndTheScript(unittest.TestCase):
    """The rule is the same choice for an AI that runs no script (ChatGPT, Grok): the two must not part."""
    NOTION = " ".join((SCRIPT.parents[1] / "rules" / "notion.md").read_text(encoding="utf-8").split())
    PASSAGES = NOTION[NOTION.index("- Write. The user asks"):NOTION.index("- One line at a time: add, replace")]
    READ_TOGETHER = "990876c9b877afe4"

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
        head = "\n".join(SCRIPT.read_text(encoding="utf-8").split("\n")[:88])
        self.assertIn('from __future__', head)   # SKILL.md sends the AI to these lines alone

    def test_a_heredoc(self):
        data = {"what": "pick up the cake", "asked": ["not_forget"], "kind": "there", "home": "other",
                "date": "2099-01-12", "time": "18:25", "days": [{"words": "12 January 2099 at 18:25", "whose": "affair"}],
                "calendar": "none", "reminders": "yes", "tz": "Asia/Jerusalem"}
        out = subprocess.run([sys.executable, str(SCRIPT), "decide", "-"], input=json.dumps(data),
                             capture_output=True, text=True, check=True).stdout
        self.assertEqual(bare(json.loads(out)), "record:other line reminder:2099-01-12T18:25")


if __name__ == "__main__":
    unittest.main()
