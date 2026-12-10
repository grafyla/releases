"""The money module: exact decimals, currencies kept apart, «ask» where rounding or a rate is missing."""
import unittest
from decimal import Decimal

from engine.scripts import money


def run(command, **data):
    return money.run(command, data)


class Exact(unittest.TestCase):
    def test_split_adds_up_and_extra_cents_go_first(self):
        out = run("split", amount="100.00", currency="ILS", parts=3)
        self.assertEqual(out["shares"], ["33.34", "33.33", "33.33"])
        self.assertEqual(out["check_sum"], "100.00")
        self.assertEqual(run("split", amount="1000", currency="JPY", parts=3)["shares"], ["334", "333", "333"])
        self.assertEqual(run("split", amount="1.000", currency="KWD", parts=3)["shares"], ["0.334", "0.333", "0.333"])

    def test_yearly_and_one_time(self):
        out = run("yearly", amount="9.99", currency="ILS", per="month", one_time="2")
        self.assertEqual(Decimal(out["per_year"]), Decimal("121.88"))

    def test_sum_per_currency(self):
        out = run("sum", items=[{"amount": "10.10", "currency": "ILS"}, {"amount": "0.20", "currency": "ILS"},
                                {"amount": "-5", "currency": "USD"}])
        self.assertEqual(out["totals"], {"ILS": "10.30", "USD": "-5.00"})

    def test_instalments_with_dates(self):
        out = run("instalments", total="1000.00", currency="ILS", count=3, first_date="2027-01-31")
        self.assertEqual(out["payments"], ["333.34", "333.33", "333.33"])
        self.assertEqual(out["dates"], ["2027-01-31", "2027-02-28", "2027-03-31"])

    def test_unit_price(self):
        self.assertEqual(run("unit_price", price="12.90", currency="ILS", quantity="0.5", unit="kg")["price"], "2.58")
        self.assertEqual(run("unit_price", price="10", currency="ILS", quantity="4", unit="pcs")["price"], "2.50")

    def test_tax_and_discount(self):
        out = run("tax", amount="100.00", currency="ILS", rate_percent="18", mode="add")
        self.assertEqual((out["gross"], out["tax"]), ("118.00", "18.00"))
        out = run("tax", amount="118.00", currency="ILS", rate_percent="18", mode="included")
        self.assertEqual(out["net"], "100.00")
        self.assertEqual(run("discount", price="200.00", currency="ILS", percent="25")["price_after"], "150.00")

    def test_convert_with_a_given_rate(self):
        out = run("convert", amount="100", **{"from": "USD", "to": "ILS"}, rate="3.65", rate_date="2026-12-10")
        self.assertEqual(out["amount"], "365.00")


class NeverGuess(unittest.TestCase):
    def test_rounding_that_changes_the_result_is_asked(self):
        out = run("discount", price="10.05", currency="ILS", percent="50")
        self.assertEqual((out["status"], out["ask"]), ("ask", "rounding"))
        self.assertEqual(out["options"], {"half_up": "5.03", "down": "5.02", "up": "5.03"})
        self.assertEqual(run("discount", price="10.05", currency="ILS", percent="50", rounding="down")["price_after"], "5.02")

    def test_a_result_that_fits_is_not_asked_and_any_other_is(self):
        self.assertEqual(run("discount", price="10.00", currency="ILS", percent="15")["price_after"], "8.50")
        # 8.4915: «down» and «half up» give 8.49, «up» gives 8.50 — a shop may round either way (B-061's class)
        out = run("discount", price="9.99", currency="ILS", percent="15")
        self.assertEqual((out["ask"], out["options"]["up"]), ("rounding", "8.50"))
        out = run("discount", price="999", currency="JPY", percent="15")
        self.assertEqual(out["ask"], "rounding")

    def test_every_currency_without_a_minor_unit_is_whole(self):
        for code in ("BIF", "DJF", "GNF", "KMF", "RWF", "VUV", "XPF", "JPY"):
            with self.subTest(code=code):
                self.assertEqual(run("split", amount="100.5", currency=code, parts=1)["reason"],
                                 "more_digits_than_the_currency_has")

    def test_the_step_of_instalments_not_given_is_said(self):
        out = run("instalments", total="300.00", currency="ILS", count=3, first_date="2027-01-31")
        self.assertEqual((out["every"], out["every_given"]), ({"months": 1}, False))
        out = run("instalments", total="300.00", currency="ILS", count=3, first_date="2027-01-31", every={"weeks": 2})
        self.assertEqual((out["every"], out["every_given"], out["dates"][1]), ({"weeks": 2}, True, "2027-02-14"))

    def test_an_amount_with_more_digits_than_its_currency_is_refused(self):
        for command, data in [("sum", {"items": [{"amount": "100.5", "currency": "JPY"}]}),
                              ("discount", {"price": "10.005", "currency": "ILS", "percent": "5"}),
                              ("tax", {"amount": "1.001", "currency": "USD", "rate_percent": "18", "mode": "add"}),
                              ("yearly", {"amount": "9.999", "currency": "ILS", "per": "month"})]:
            with self.subTest(command=command):
                self.assertEqual(money.run(command, data)["reason"], "more_digits_than_the_currency_has")

    def test_several_currencies_give_each_total_and_ask_for_one(self):
        out = run("sum", items=[{"amount": "100.00", "currency": "USD"}, {"amount": "200.00", "currency": "ILS"}])
        self.assertEqual((out["status"], out["ask"], out["totals"]), ("ask", "currencies_differ",
                                                                      {"USD": "100.00", "ILS": "200.00"}))
        out = run("sum", items=[{"amount": "100.00", "currency": "ILS"}, {"amount": "0.50", "currency": "NIS"}])
        self.assertEqual((out["status"], out["total"], out["currency"]), ("ok", "100.50", "ILS"))

    def test_instalments_without_a_first_date_ask_for_it_with_the_payments(self):
        out = run("instalments", total="1000.00", currency="ILS", count=3)
        self.assertEqual((out["status"], out["ask"], out["payments"]),
                         ("ask", "first_date_needed", ["333.34", "333.33", "333.33"]))

    def test_rate_is_never_guessed(self):
        self.assertEqual(run("convert", amount="100", **{"from": "USD", "to": "ILS"})["ask"], "rate_needed")
        self.assertEqual(run("convert", amount="100", **{"from": "USD", "to": "ILS"}, rate="3.65")["ask"], "rate_date_needed")

    def test_weeks_and_days_per_year_are_asked(self):
        self.assertEqual(run("yearly", amount="10", currency="ILS", per="week")["ask"], "weeks_in_a_year")
        self.assertEqual(run("yearly", amount="10", currency="ILS", per="day")["ask"], "days_in_a_year")
        self.assertEqual(run("yearly", amount="10", currency="ILS", per="week", times_per_year=52)["per_year"], "520")

    def test_refusals(self):
        cases = [("split", {"amount": 10.5, "currency": "ILS", "parts": 2}, "not_exact_number"),
                 ("split", {"amount": "1 249,90", "currency": "ILS", "parts": 2}, "not_a_plain_number"),
                 ("split", {"amount": "10.00", "currency": "₪", "parts": 2}, "currency_code_needed"),
                 ("split", {"amount": "10.005", "currency": "ILS", "parts": 2}, "more_digits_than_the_currency_has"),
                 ("split", {"amount": "10.00", "currency": "ILS", "parts": 0}, "whole_number_needed"),
                 ("unit_price", {"price": "5", "currency": "ILS", "quantity": "1", "unit": "kg", "per": "100ml"}, "units_do_not_match"),
                 ("discount", {"price": "5", "currency": "ILS", "off": "6"}, "discount_bigger_than_price"),
                 ("discount", {"price": "5", "currency": "ILS"}, "give_percent_or_off")]
        for command, data, reason in cases:
            with self.subTest(command=command, data=data):
                out = money.run(command, data)
                self.assertEqual((out["status"], out["reason"]), ("refuse", reason))

    def test_a_currency_is_an_iso_code_and_nis_is_the_shekel(self):
        self.assertEqual(run("split", amount="10.00", currency="NIS", parts=2)["currency"], "ILS")
        self.assertEqual(run("split", amount="10.00", currency="usd", parts=2)["currency"], "USD")
        for code in ("VAT", "SUM", "XYZ"):
            with self.subTest(code=code):
                self.assertEqual(run("split", amount="10.00", currency=code, parts=2)["reason"], "unknown_currency_code")

    def test_nothing_negative_where_it_makes_no_sense(self):
        for command, data in [("discount", {"price": "100", "currency": "ILS", "percent": "-10"}),
                              ("discount", {"price": "100", "currency": "ILS", "off": "-1"}),
                              ("discount", {"price": "-100", "currency": "ILS", "off": "1"}),
                              ("tax", {"amount": "100", "currency": "ILS", "rate_percent": "-18", "mode": "add"})]:
            with self.subTest(command=command, data=data):
                self.assertEqual(money.run(command, data)["reason"], "must_not_be_negative")

    def test_missing_currency_in_a_list_is_asked(self):
        out = run("sum", items=[{"amount": "10", "currency": "ILS"}, {"amount": "3"}])
        self.assertEqual((out["ask"], out["index"]), ("currency_of_item", 1))


if __name__ == "__main__":
    unittest.main()
