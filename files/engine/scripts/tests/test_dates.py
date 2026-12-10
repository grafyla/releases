"""The dates module: exact results, and «ask» or «refuse» where a guess would be wrong."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

from engine.scripts import dates

SCRIPT = Path(dates.__file__)


def run(command, **data):
    return dates.run(command, data)


class Exact(unittest.TestCase):
    def test_three_weeks(self):
        self.assertEqual(run("shift", date="2026-12-10", add={"weeks": 3})["date"], "2026-12-31")

    def test_month_end_is_clamped_and_said(self):
        out = run("shift", date="2027-01-31", add={"months": 1})
        self.assertEqual((out["date"], out["clamped"]), ("2027-02-28", True))
        self.assertEqual(run("shift", date="2028-01-31", add={"months": 1})["date"], "2028-02-29")
        self.assertEqual(run("shift", date="2024-02-29", add={"years": 1})["date"], "2025-02-28")

    def test_days_before_and_between(self):
        self.assertEqual(run("shift", date="2027-03-01", add={"days": -14})["date"], "2027-02-15")
        self.assertEqual(run("between", **{"from": "2026-12-10", "to": "2027-01-01"})["days"], 22)

    def test_weekday(self):
        self.assertEqual(run("weekday", date="2026-12-10")["weekday"], "Thursday")

    def test_convert_crosses_midnight(self):
        out = run("convert", date="2026-12-10", time="23:30", from_tz="America/New_York", to_tz="Asia/Jerusalem")
        self.assertEqual((out["date"], out["time"], out["day_changed"]), ("2026-12-11", "06:30", True))

    def test_summer_offsets_differ_from_winter(self):
        winter = run("moment", date="2026-12-10", time="09:00", tz="Asia/Jerusalem")
        summer = run("moment", date="2026-07-10", time="09:00", tz="Asia/Jerusalem")
        self.assertEqual((winter["offset"], summer["offset"]), ("UTC+02:00", "UTC+03:00"))

    def test_gap_weeks_between_regions(self):
        # 2027: the US moves on 14 March, Israel on 26 March, the EU on 28 March
        out = run("convert", date="2027-03-20", time="12:00", from_tz="Asia/Jerusalem", to_tz="America/New_York")
        self.assertEqual(out["time"], "06:00")

    def test_recur_keeps_the_day_of_month(self):
        out = run("recur", start="2027-01-31", every={"months": 1}, count=4)
        self.assertEqual(out["dates"], ["2027-01-31", "2027-02-28", "2027-03-31", "2027-04-30"])
        self.assertEqual(out["clamped"], ["2027-02-28", "2027-04-30"])
        self.assertEqual(run("recur", start="2026-12-10", every={"weeks": 4}, count=2)["dates"],
                         ["2026-12-10", "2027-01-07"])

    def test_phase_and_fresh(self):
        out = run("phase", today="2026-12-10", items=[
            {"name": "a", "start": "2026-12-20"}, {"name": "b", "start": "2026-12-01", "end": "2026-12-10"},
            {"name": "c", "start": "2026-11-01", "end": "2026-11-30"}])["items"]
        self.assertEqual([(x["phase"], x.get("days_until", x.get("days_left", x.get("days_since")))) for x in out],
                         [("upcoming", 10), ("ongoing", 0), ("past", 10)])
        f = run("fresh", today="2026-12-10", checked="2026-09-01", max_days=60)
        self.assertEqual((f["days_since_checked"], f["stale"]), (100, True))

    def test_now_reads_the_clock_in_the_zone(self):
        out = run("now", tz="Asia/Jerusalem")
        self.assertEqual(out["status"], "ok")
        self.assertIn(out["offset"], ("UTC+02:00", "UTC+03:00"))


class NeverGuess(unittest.TestCase):
    def test_skipped_hour_is_asked(self):
        out = run("moment", date="2027-03-26", time="02:30", tz="Asia/Jerusalem")
        self.assertEqual((out["status"], out["ask"]), ("ask", "time_does_not_exist"))
        out = run("moment", date="2027-03-14", time="02:30", tz="America/New_York")
        self.assertEqual(out["ask"], "time_does_not_exist")

    def test_repeated_hour_is_asked_with_both_options(self):
        out = run("moment", date="2026-10-25", time="01:30", tz="Asia/Jerusalem")
        self.assertEqual(out["ask"], "time_happens_twice")
        self.assertEqual(len(out["options"]), 2)
        out = run("convert", date="2026-10-25", time="02:30", from_tz="Europe/Berlin", to_tz="Asia/Jerusalem")
        self.assertEqual(out["ask"], "time_happens_twice")

    def test_a_time_with_its_half_of_day_is_read(self):
        self.assertEqual(run("moment", date="2026-12-10", time="7:30 pm", tz="Asia/Jerusalem")["moment"],
                         "2026-12-10T19:30+02:00")
        self.assertEqual(run("moment", date="2026-12-10", time="12:05 a.m.", tz="Asia/Jerusalem")["moment"],
                         "2026-12-10T00:05+02:00")

    def test_half_of_day_is_asked(self):
        self.assertEqual(run("moment", date="2026-12-10", time="7:30", tz="Asia/Jerusalem")["ask"], "which_half_of_day")

    def test_refusals(self):
        cases = [("shift", {"date": "10.12.2026", "add": {"days": 1}}, "not_iso_date"),
                 ("shift", {"date": "2027-02-30", "add": {"days": 1}}, "no_such_date"),
                 ("shift", {"date": "2026-12-10"}, "missing"),
                 ("shift", {"date": "2026-12-10", "add": {"days": 1, "weeks": 1}}, "one_unit_needed"),
                 ("shift", {"date": "2026-12-10", "add": {"days": 1.5}}, "not_whole_number"),
                 ("moment", {"date": "2026-12-10", "time": "25:00", "tz": "Asia/Jerusalem"}, "no_such_time"),
                 ("moment", {"date": "2026-12-10", "time": "10:00", "tz": "Mars/Base"}, "unknown_zone"),
                 ("moment", {"date": "2026-12-10", "time": "10:00"}, "missing"),
                 ("fresh", {"today": "2026-12-10", "checked": "2027-01-01", "max_days": 30}, "checked_in_the_future"),
                 ("phase", {"today": "2026-12-10", "items": [{"start": "2026-12-10", "end": "2026-12-01"}]}, "end_before_start"),
                 ("nosuch", {}, "unknown_command")]
        for command, data, reason in cases:
            with self.subTest(command=command, data=data):
                out = dates.run(command, data)
                self.assertEqual((out["status"], out["reason"]), ("refuse", reason))

    def test_between_gives_both_counts(self):
        out = run("between", **{"from": "2026-12-01", "to": "2026-12-10"})
        self.assertEqual((out["days"], out["days_counting_both_ends"]), (9, 10))
        out = run("between", **{"from": "2026-12-10", "to": "2026-12-10"})
        self.assertEqual((out["days"], out["days_counting_both_ends"]), (0, 1))
        self.assertEqual(run("fresh", today="2026-12-10", checked="2026-12-01", max_days=-1)["reason"],
                         "must_not_be_negative")

    def test_a_machine_with_no_zone_data_says_so(self):
        from unittest import mock
        with mock.patch("zoneinfo.available_timezones", return_value=set()), \
                mock.patch("zoneinfo.ZoneInfo", side_effect=__import__("zoneinfo").ZoneInfoNotFoundError("x")):
            out = run("now", tz="Asia/Jerusalem")
        self.assertEqual((out["status"], out["reason"]), ("refuse", "no_zone_data_here"))
        self.assertEqual(run("now", tz="Mars/Olympus")["reason"], "unknown_zone")

    def test_a_date_stays_a_date(self):
        out = run("shift", date="2026-12-10", add={"days": 1})
        self.assertEqual(set(out), {"status", "date", "weekday", "clamped"})


class CommandLine(unittest.TestCase):
    def test_json_in_json_out(self):
        p = subprocess.run([sys.executable, str(SCRIPT), "weekday", '{"date": "2026-12-10"}'],
                           capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(p.stdout)["weekday"], "Thursday")

    def test_bad_input_is_a_refusal_not_a_crash(self):
        p = subprocess.run([sys.executable, str(SCRIPT), "weekday", "not json"], capture_output=True, text=True)
        self.assertEqual((p.returncode, json.loads(p.stdout)["reason"]), (2, "bad_json"))
        p = subprocess.run([sys.executable, str(SCRIPT), "weekday", "[]"], capture_output=True, text=True)
        self.assertEqual(json.loads(p.stdout)["reason"], "input_not_an_object")



class AfterTheFirstMeasure(unittest.TestCase):
    """Classes of error the measure of 10.12.2026 found (memory-files #2250, 7584809767), one test each."""

    def test_a_zone_abbreviation_is_asked_utc_is_not(self):
        for tz in ("EST", "IST", "CET", "GMT", "Israel"):
            with self.subTest(tz=tz):
                out = run("moment", date="2026-07-15", time="14:00", tz=tz)
                self.assertEqual((out["status"], out["ask"]), ("ask", "zone_is_an_abbreviation"))
        self.assertEqual(run("moment", date="2026-07-15", time="14:00", tz="UTC")["offset"], "UTC+00:00")
        self.assertEqual(run("moment", date="2026-07-15", time="14:00", tz="America/New_York")["offset"], "UTC-04:00")

    def test_an_hour_the_clock_skips_offers_both_readings(self):
        out = run("moment", date="2026-03-27", time="02:30", tz="Asia/Jerusalem")
        self.assertEqual((out["ask"], len(out["options"])), ("time_does_not_exist", 2))

    def test_exactly_so_many_hours_later_across_the_change_of_clock(self):
        out = run("later", date="2026-10-24", time="12:00", tz="Asia/Jerusalem", add={"hours": 24})
        self.assertEqual((out["date"], out["time"], out["offset_changed"]), ("2026-10-25", "11:00", True))
        out = run("later", date="2026-12-10", time="23:30", tz="Asia/Jerusalem", add={"minutes": 45})
        self.assertEqual((out["date"], out["time"]), ("2026-12-11", "00:15"))
        self.assertEqual(run("later", date="2026-12-10", time="10:00", tz="UTC", add={"days": 1})["reason"],
                         "one_unit_needed")

    def test_the_json_may_come_on_standard_input(self):
        p = subprocess.run([sys.executable, str(SCRIPT), "weekday", "-"], input='{"date": "2026-12-10", "note": "McDonald\'s"}',
                           capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(p.stdout)["weekday"], "Thursday")


if __name__ == "__main__":
    unittest.main()
