"""Offline tests. Every price here is invented."""

import contextlib
import io
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import forecast_capitals as tool


def rows(prices, product="1", month="2026-01"):
    return [
        {"id": product, "product": "RICE", "uf": uf, "city": uf, "month": month, "price": str(price)}
        for uf, price in prices.items()
    ]


JANUARY = rows({"ES": 10, "SP": 10, "RJ": 10, "MG": 10})
FEBRUARY = rows({"ES": 20, "SP": 11, "RJ": 12, "MG": 13}, month="2026-02")


class ForecastCapitals(unittest.TestCase):
    def states(self, *lists):
        return tool.tables([("2026-03-05", [r for rows in lists for r in rows])], ["1"])[0]["1"]

    def run_main(self, copies, *args):
        out = io.StringIO()
        with mock.patch.object(tool.conab_prices, "load", return_value=copies):
            with contextlib.redirect_stdout(out):
                tool.main([*args])
        return out.getvalue().splitlines()

    def test_the_forecast_uses_the_median_change_not_the_city_change(self):
        # Changes are 2.0, 1.1, 1.2 and 1.3, so the median is 1.25.
        self.assertEqual(tool.forecast(self.states(JANUARY, FEBRUARY), "ES", "2026-02"), (20, 25))

    def test_too_few_capitals_give_no_forecast(self):
        self.assertIsNone(tool.forecast(self.states(JANUARY[:3], FEBRUARY[:3]), "ES", "2026-02"))

    def test_months_cross_the_year(self):
        self.assertEqual(tool.shift("2026-11", 3), "2027-02")
        self.assertEqual(tool.shift("2026-01", -1), "2025-12")

    def test_prices_before_the_source_changed_are_left_out(self):
        self.assertEqual(self.states(rows({"ES": 10}, month="2025-08")), {})

    def test_two_prices_for_one_month_are_not_used(self):
        self.assertEqual(self.states(rows({"ES": 10}), rows({"ES": 12})), {})

    def test_the_first_published_price_stays_after_a_revision(self):
        copies = [("2026-02-05", rows({"ES": 10})), ("2026-03-05", rows({"ES": 12}))]
        self.assertEqual(tool.tables(copies, ["1"])[0]["1"]["ES"], {"2026-01": 10})

    def test_past_errors_by_hand(self):
        march = rows({"ES": 20, "SP": 11, "RJ": 12, "MG": 13}, month="2026-03")
        prices = {"1": self.states(JANUARY, FEBRUARY, march)}
        count, rule, same = tool.backtest(prices, 1, lambda uf: uf == "ES")["1"]
        # Only February has a change to use. It forecasts 25 for March, and the price was 20.
        self.assertEqual((count, rule, same), (1, 25, 0))

    def test_last_year_is_compared_only_where_it_exists(self):
        states = {uf: {} for uf in ("ES", "SP", "RJ", "MG")}
        for number in range(14):
            for months in states.values():
                months[tool.shift("2025-09", number)] = 10
        states["ES"]["2025-10"], states["ES"]["2026-10"] = 5, 8
        result = tool.backtest({"1": states}, 1, lambda uf: uf == "ES", last_year=True)
        # Only September and October 2026 have a price one year earlier.
        count, rule, same, year = result["1"]
        self.assertEqual((count, rule, same, year), (2, 12.5, 12.5, 18.75))
        self.assertIn("| Average of the forecasts | 2 |", tool.table(result, {"1": "RICE"}))

    def test_a_redirected_output_is_utf8(self):
        out = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
        copies = [("2026-03-05", [{**row, "product": "MOÍDO"} for row in JANUARY + FEBRUARY])]
        with mock.patch.object(tool.conab_prices, "load", return_value=copies):
            with contextlib.redirect_stdout(out):
                tool.main(["ES", "1"])
        out.flush()
        self.assertIn("MOÍDO".encode(), out.buffer.getvalue())

    def test_the_output_can_be_scored(self):
        lines = self.run_main([("2026-03-05", JANUARY + FEBRUARY)], "es", "1")
        self.assertEqual(lines[0], "made,month,product,price,warning")
        self.assertEqual(lines[1].split(",")[1:], ["2026-05", "RICE", "25.00", "yes"])

    def test_an_unknown_capital_is_an_error(self):
        with self.assertRaisesRegex(ValueError, "No comparable price in XX"):
            self.run_main([("2026-03-05", JANUARY)], "XX")
        with self.assertRaisesRegex(ValueError, "No comparable price in XX"):
            self.run_main([("2026-03-05", JANUARY)], "XX", "1")

    def test_a_default_product_missing_in_the_capital_is_skipped_aloud(self):
        copies = [("2026-03-05", JANUARY + FEBRUARY + rows({"SP": 5}, product="2"))]
        err = io.StringIO()
        with mock.patch.object(tool, "PRODUCTS", ["1", "2"]), contextlib.redirect_stderr(err):
            lines = self.run_main(copies, "ES")
        self.assertEqual(len(lines), 2)
        self.assertIn("Skipped, no price in ES", err.getvalue())
        with self.assertRaisesRegex(ValueError, "in ES for product 2"):
            self.run_main(copies, "ES", "1", "2")


if __name__ == "__main__":
    unittest.main()
