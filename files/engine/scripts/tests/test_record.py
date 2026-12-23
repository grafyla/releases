"""The record module: numbers read as written, «ask» on an ambiguous separator, «not checked» on a
missing field — never «matched» without the evidence."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from engine.scripts import record

HERE = Path(record.__file__).resolve().parent


def run(command, **data):
    return record.run(command, data)


class Parse(unittest.TestCase):
    def test_locales(self):
        for text, value, cur in [("1 249,90 ₪", "1249.90", "ILS"), ("1,234.56", "1234.56", None),
                                 ("1.234,56", "1234.56", None), ("-12", "-12", None),
                                 ("1.234.567", "1234567", None), ("USD 12.5", "12.5", "USD"), ("€ 3,5", "3.5", "EUR")]:
            with self.subTest(text=text):
                out = run("parse", text=text)
                self.assertEqual((out["status"], out["value"], out["currency"]), ("ok", value, cur))

    def test_three_digits_after_one_separator_is_asked(self):
        for text in ("1,234", "1.234"):
            out = run("parse", text=text)
            self.assertEqual((out["status"], out["ask"]), ("ask", "thousands_or_decimal"))
        self.assertEqual(run("parse", text="1,234", locale="comma")["value"], "1.234")
        self.assertEqual(run("parse", text="1,234", locale="dot")["value"], "1234")

    def test_a_sign_several_currencies_share_gives_no_currency(self):
        for text, sign, options in [("$100", "$", 7), ("¥500", "¥", 2), ("12.50 $", "$", 7)]:
            with self.subTest(text=text):
                out = run("parse", text=text)
                self.assertEqual((out["status"], out["currency"], out["currency_sign"], len(out["currency_options"])),
                                 ("ok", None, sign, options))
        self.assertEqual(run("parse", text="$100", currency="CAD")["currency"], "CAD")
        self.assertEqual(run("parse", text="USD $100")["currency"], "USD")
        for text, cur in [("US$100", "USD"), ("CA$ 5", "CAD"), ("A$5", "AUD"), ("CN¥ 8", "CNY"), ("100 NIS", "ILS"),
                          ('120 ש"ח', "ILS"), ("120 ש״ח", "ILS")]:
            with self.subTest(text=text):
                self.assertEqual(run("parse", text=text)["currency"], cur)

    def test_a_currency_given_against_the_paper_is_asked(self):
        out = run("parse", text="₪100", currency="USD")
        self.assertEqual((out["ask"], out["written"], out["given"]), ("currency_differs", "ILS", "USD"))
        self.assertEqual(run("parse", text="EUR $5")["ask"], "two_currencies")

    def test_three_capitals_are_a_currency_only_if_iso(self):
        self.assertEqual(run("parse", text="VAT 17")["reason"], "not_a_number")
        self.assertEqual(run("parse", text="17 SUM")["reason"], "not_a_number")

    def test_a_space_groups_thousands_only(self):
        for text in ("12 34", "1 249 ,90"):
            with self.subTest(text=text):
                self.assertEqual(run("parse", text=text)["reason"], "separators_do_not_fit")
        self.assertEqual(run("parse", text="10 $ 5 $")["reason"], "currency_twice")
        self.assertEqual(run("parse", text="1 234 567")["value"], "1234567")

    def test_refusals(self):
        for text, reason in [("abc", "not_a_number"), ("", "missing"), ("1.23.45", "separators_do_not_fit")]:
            with self.subTest(text=text):
                self.assertEqual(run("parse", text=text)["reason"], reason)
        self.assertEqual(run("parse", text="10 $ 5 €")["ask"], "two_currencies")


class BeforeAndAfter(unittest.TestCase):
    def test_before_matches_the_paper(self):
        out = run("before", source="1 249,90 ₪", planned={"value": "1249.90", "currency": "ILS"})
        self.assertEqual(out["result"], "matched")
        out = run("before", source="1 249,90 ₪", planned={"value": "1294.90", "currency": "ILS"})
        self.assertEqual((out["result"], out["differs"][0]["field"]), ("differs", "value"))

    def test_after_same_number_written_differently(self):
        out = run("after", confirmed={"value": "10.00", "currency": "ILS"}, read_back={"value": "10,00", "currency": "ILS"})
        self.assertEqual(out["result"], "matched")

    def test_after_never_matches_on_a_missing_field(self):
        out = run("after", confirmed={"value": "10.00", "date": "2026-12-10"}, read_back={"value": "10.00"})
        self.assertEqual((out["result"], out["not_checked"]), ("not_checked", ["date"]))
        self.assertEqual(run("after", confirmed={"value": "1"}, read_back={})["result"], "not_checked")

    def test_after_the_same_number_in_another_currency_differs(self):
        out = run("after", confirmed={"amount": "1249.90 ₪"}, read_back={"amount": "1249.90 US$"})
        self.assertEqual(out["result"], "differs")
        # the currency read back nowhere: the number agrees, the currency is not checked — never «matched»
        out = run("after", confirmed={"amount": "1249.90 ₪"}, read_back={"amount": "1249.90"})
        self.assertEqual(out["result"], "not_checked")
        out = run("after", confirmed={"amount": "1 249,90 ₪"}, read_back={"amount": 1249.9, "currency": "ILS"})
        self.assertEqual(out["result"], "matched")

    def test_after_number_and_unit_are_not_interchangeable(self):
        out = run("after", confirmed={"value": "120", "unit": "mmHg"}, read_back={"value": "120", "unit": "kPa"})
        self.assertEqual(out["result"], "differs")
        out = run("after", confirmed={"value": "-5"}, read_back={"value": "5"})
        self.assertEqual(out["result"], "differs")
        out = run("after", confirmed={"value": "0"}, read_back={"value": ""})
        self.assertEqual(out["result"], "not_checked")


class Duplicate(unittest.TestCase):
    def test_same_source_amount_date_is_asked_not_merged(self):
        out = run("duplicate", candidate={"source": "Receipt 77", "amount": "49.90", "date": "2026-12-10", "currency": "ILS"},
                  existing=[{"source": "receipt 77", "amount": "49,90", "date": "10.12.2026", "currency": "₪"},
                            {"source": "Other", "amount": "49.90", "date": "2026-12-10", "currency": "ILS"},
                            {"source": "Receipt 77", "amount": "49.90", "date": "2026-12-03", "currency": "ILS"},
                            {"source": "Receipt 77", "amount": "49.90", "date": "2026-12-10", "currency": "USD"},
                            {"source": "Receipt 77", "amount": "49.90", "currency": "ILS"}])
        # every key the same: one row; a different shop, date or currency is another purchase, not a question
        self.assertEqual((out["result"], [r["index"] for r in out["rows"]], out["not_compared"]),
                         ("possible_duplicate", [0], [4]))
        self.assertIn("never merge", out["note"])

    def test_a_new_row_without_a_key_is_not_checked(self):
        for missing in ("source", "amount", "date", "currency"):
            cand = {"source": "Shop", "amount": "10.00", "date": "2026-12-10", "currency": "ILS"}
            del cand[missing]
            with self.subTest(missing=missing):
                out = run("duplicate", candidate=cand, existing=[{"source": "Shop", "amount": "10.00",
                                                                  "date": "2026-12-10", "currency": "ILS"}])
                self.assertEqual((out["result"], out["missing"]), ("not_checked", [missing]))

    def test_a_date_that_may_be_either_way_is_asked(self):
        out = run("duplicate", candidate={"source": "Shop", "amount": "10.00", "date": "12/01/2026", "currency": "ILS"},
                  existing=[{"source": "Shop", "amount": "10.00", "date": "2026-01-12", "currency": "ILS"}])
        self.assertEqual(out["ask"], "day_or_month_first")

    def test_nothing_alike(self):
        out = run("duplicate", candidate={"source": "a", "amount": "5", "date": "2026-12-10", "currency": "ILS"},
                  existing=[{"source": "a", "amount": "6", "date": "2026-12-11", "currency": "ILS"}])
        self.assertEqual(out["result"], "no_duplicate_found")



class AloneInAFolder(unittest.TestCase):
    """The plugin puts the scripts in one folder of its skill, with nothing else: each runs from there."""

    def test_each_script_runs_from_a_folder_of_its_own(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("dates.py", "money.py", "record.py", "affair.py"):
                shutil.copy(HERE / name, tmp)
            for script, command, data, key, want in [
                    ("record.py", "parse", {"text": "1 249,90 ₪"}, "value", "1249.90"),
                    ("money.py", "split", {"amount": "100.00", "currency": "ILS", "parts": 3}, "shares",
                     ["33.34", "33.33", "33.33"]),
                    ("dates.py", "shift", {"date": "2026-12-10", "add": {"weeks": 3}}, "date", "2026-12-31"),
                    ("affair.py", "check", {"plan": "nothing"}, "complete", True)]:
                with self.subTest(script=script):
                    p = subprocess.run([sys.executable, str(Path(tmp) / script), command, json.dumps(data)],
                                       capture_output=True, text=True, cwd="/", check=True)
                    self.assertEqual(json.loads(p.stdout)[key], want)



class AfterTheFirstMeasure(unittest.TestCase):
    """Classes of error the measure of 10.12.2026 found (memory-files #2250, 7584809767) and the fresh-eye
    read of CORE-18 found, one test each — written for the class, not for a case of the sealed set."""

    def test_signs_that_may_mean_two_things_are_asked(self):
        for text, code in [("(45.00)", "brackets_may_mean_minus"), ("45-", "sign_unclear"), ("4-5", "sign_unclear"),
                           ("1,23,456", "irregular_grouping"), ("12,34.5", "irregular_grouping"),
                           ("\u0663\u0664\u0665", "other_digits")]:
            with self.subTest(text=text):
                self.assertEqual(run("parse", text=text).get("ask"), code)
        self.assertEqual(run("parse", text="1 249,90 ₪ ₪")["reason"], "currency_twice")
        self.assertEqual(run("parse", text="12 ILS ILS")["reason"], "currency_twice")

    def test_an_id_or_a_phone_is_compared_digit_by_digit(self):
        for a, b in [("012345678", "12345678"), ("0501234567", "501234567"), ("050-123-4567", "501234567")]:
            with self.subTest(a=a, b=b):
                self.assertEqual(run("after", confirmed={"value": a}, read_back={"value": b})["result"], "differs")
        self.assertEqual(run("after", confirmed={"value": "050-123-4567"}, read_back={"value": "0501234567"})["result"],
                         "matched")

    def test_a_currency_written_differently_is_the_same_currency(self):
        out = run("after", confirmed={"amount": "10.00", "currency": "₪"}, read_back={"amount": "10.00", "currency": "ILS"})
        self.assertEqual(out["result"], "matched")
        out = run("after", confirmed={"amount": "10.00", "currency": "NIS"}, read_back={"amount": "10.00", "currency": "ILS"})
        self.assertEqual(out["result"], "matched")
        out = run("after", confirmed={"amount": "10.00", "currency": "$"}, read_back={"amount": "10.00", "currency": "USD"})
        self.assertEqual((out["status"], out["ask"]), ("ask", "which_currency"))
        out = run("after", confirmed={"amount": "10.00", "currency": "$"}, read_back={"amount": "10.00", "currency": "ILS"})
        self.assertEqual(out["result"], "differs")

    def test_a_unit_written_in_another_language_is_the_same_unit(self):
        for a, b, result in [("кг", "kg", "matched"), ("мг", "mg", "matched"), ("мкг", "mg", "differs"),
                             ('מ"ג', "mg", "matched"), ("KG", "kg", "matched"), ("g", "kg", "differs")]:
            with self.subTest(a=a, b=b):
                out = run("before", source={"value": "5", "unit": a}, planned={"value": "5", "unit": b})
                self.assertEqual(out["result"], result)

    def test_dates_with_dots_are_day_first_and_slashes_may_be_asked(self):
        out = run("after", confirmed={"date": "10.12.2026"}, read_back={"date": "2026-12-10"})
        self.assertEqual(out["result"], "matched")
        out = run("after", confirmed={"date": "25/12/2026"}, read_back={"date": "2026-12-25"})
        self.assertEqual(out["result"], "matched")
        self.assertEqual(run("after", confirmed={"date": "12/01/2026"}, read_back={"date": "2026-01-12"})["ask"],
                         "day_or_month_first")

    def test_before_a_record_of_a_date_only(self):
        out = run("before", source="10.12.2026", planned={"date": "2026-12-10"})
        self.assertEqual(out["result"], "matched")
        out = run("before", source="10.12.2026", planned={"date": "2026-12-11"})
        self.assertEqual(out["result"], "differs")

    def test_an_amount_on_the_paper_and_none_in_the_record_is_asked(self):
        out = run("before", source="1 249,90 ₪", planned={"currency": "ILS"})
        self.assertEqual((out["status"], out["ask"]), ("ask", "amount_not_in_planned"))
        # the same when the paper's line comes as its fields
        out = run("before", source={"amount": "1 249,90 ₪"}, planned={"currency": "ILS"})
        self.assertEqual((out["status"], out["ask"]), ("ask", "amount_not_in_planned"))
        out = run("before", source={"amount": "1249.90", "currency": "ILS"}, planned={"amount": "1249.90"})
        self.assertEqual((out["status"], out["ask"]), ("ask", "currency_not_in_planned"))
        out = run("before", source={"amount": "1249.90", "currency": "ILS"}, planned={"amount": "1 249,90 ₪"})
        self.assertEqual(out["result"], "matched")
        self.assertEqual(run("before", source="10.12.2026", planned={"date": "2026-12-10"})["result"], "matched")

    def test_a_currency_on_the_paper_and_none_in_the_record_is_asked(self):
        out = run("before", source="1 249,90 ₪", planned={"value": "1249.90"})
        self.assertEqual((out["status"], out["ask"]), ("ask", "currency_not_in_planned"))
        out = run("before", source="1 249,90 ₪", planned={"value": "1 249,90 ₪"})
        self.assertEqual(out["result"], "matched")
        out = run("before", source="$12.50", planned={"value": "12.50", "currency": "ILS"})
        self.assertEqual(out["result"], "differs")

    def test_a_date_written_in_words_is_read_and_a_date_not_read_is_asked(self):
        for written in ("3 апр 2026", "3 апреля 2026 г.", "3 April 2026", "April 3, 2026", "3 באפריל 2026"):
            with self.subTest(written=written):
                self.assertEqual(run("before", source=written, planned={"date": "2026-04-03"})["result"], "matched")
        self.assertEqual(run("before", source="3 мая 2026", planned={"date": "2026-03-03"})["result"], "differs")
        self.assertEqual(run("before", source="3 апр", planned={"date": "2026-04-03"})["ask"], "date_in_words_not_whole")
        # Tolik's review: a word that only begins like a month is no month
        for words in ("10 маркировки 2026", "10 декабрьских 2026", "10 מאיתנו 2026"):
            with self.subTest(words=words):
                self.assertEqual(run("date", text=words)["status"], "refuse")
        self.assertEqual(run("date", text="10 сентября 2026")["date"], "2026-09-10")
        self.assertEqual(run("after", confirmed={"date": "2026-04-03"}, read_back={"date": "the 3rd 2026"})["ask"],
                         "date_not_read")
        # a date the user gave, read back with an hour added: not the same value
        self.assertEqual(run("after", confirmed={"date": "2026-04-03"}, read_back={"date": "2026-04-03T00:00:00Z"})["result"],
                         "differs")

    def test_the_second_read(self):
        """The fresh-eye second read of 10.12.2026: letters in an ID, a name that looks like a date, a time
        with or without its leading zero, a currency in words, a written date and time handed to dates.py."""
        for a, b in [("POL-2024-001", "INV-2024-001"), ("AB 12-34", "CD 12-34")]:
            with self.subTest(a=a, b=b):
                self.assertEqual(run("after", confirmed={"value": a}, read_back={"value": b})["result"], "differs")
        self.assertEqual(run("after", confirmed={"value": "pol-2024-001"}, read_back={"value": "POL 2024 001"})["result"],
                         "matched")
        for name in ("Decathlon 3", "Mayo Clinic 12", "Marina 5"):
            with self.subTest(name=name):
                self.assertEqual(run("after", confirmed={"source": name}, read_back={"source": name})["result"], "matched")
        out = run("duplicate", candidate={"source": "Marina 5", "amount": "5.00", "date": "2026-12-10", "currency": "ILS"},
                  existing=[{"source": "Marina Bay 5", "amount": "5.00", "date": "2026-12-10", "currency": "ILS"}])
        self.assertEqual(out["result"], "no_duplicate_found")
        for a, b, result in [("9:30 am", "09:30", "matched"), ("7:30 pm", "19:30", "matched"), ("9:30", "10:30", "differs"),
                             ("21:30", "21:30:00", "matched")]:
            with self.subTest(a=a, b=b):
                self.assertEqual(run("after", confirmed={"time": a}, read_back={"time": b})["result"], result)
        # the third read: «7:30» against «07:30» is the same only if morning was meant
        self.assertEqual(run("after", confirmed={"time": "7:30"}, read_back={"time": "07:30"})["ask"], "which_half_of_day")
        for word in ("Шекель", "шекелей", "שקל", "shekel"):
            with self.subTest(word=word):
                self.assertEqual(run("after", confirmed={"amount": "10", "currency": word},
                                     read_back={"amount": "10", "currency": "ILS"})["result"], "matched")
        out = run("after", confirmed={"amount": "10", "currency": "фантики"}, read_back={"amount": "10", "currency": "ILS"})
        # a currency it cannot read: the field, and the amount it belongs to, are not checked — never refused whole
        self.assertEqual((out["result"], out["not_checked"]), ("not_checked", ["amount", "currency"]))
        self.assertEqual(run("date", text="3 апреля 2026", time="7:30 pm"),
                         {"status": "ok", "date": "2026-04-03", "time": "19:30"})
        self.assertEqual(run("date", time="7:30")["ask"], "which_half_of_day")
        self.assertEqual(run("date", time="07:30")["time"], "07:30")
        self.assertEqual(run("date", text="12/01/2026")["ask"], "day_or_month_first")

    def test_the_third_read_a_number_in_a_text_keeps_its_point(self):
        for field, a, b in [("dose", "2.5 mg", "25 mg"), ("findings", "Hb 13.5 g/dL", "Hb 135 g/dL"),
                            ("quantity", "1.5", "15"), ("rate", "3.5%", "35%"), ("every", "1/2", "12"),
                            ("Сумма", "12.50", "1250")]:
            with self.subTest(field=field, a=a):
                self.assertEqual(run("after", confirmed={field: a}, read_back={field: b})["result"], "differs")
        for field, a, b in [("dose", "2.5 mg", "2,5 mg"), ("Сумма", "12.50", "12,50"), ("findings", "Hb 13.5", "hb 13.50")]:
            with self.subTest(field=field, a=a):
                self.assertEqual(run("after", confirmed={field: a}, read_back={field: b})["result"], "matched")

    def test_an_ambiguous_number_read_back(self):
        # no reading of «1,234» is 1234.56: it differs either way; one reading of it is 1234: asked
        self.assertEqual(run("after", confirmed={"value": "1234.56"}, read_back={"value": "1,234"})["result"], "differs")
        self.assertEqual(run("after", confirmed={"value": "1234"}, read_back={"value": "1,234"})["ask"],
                         "thousands_or_decimal")


if __name__ == "__main__":
    unittest.main()
