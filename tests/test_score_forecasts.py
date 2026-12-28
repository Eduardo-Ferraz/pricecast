"""Every price here is invented. Expected values were worked out by hand."""

import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import score_forecasts as score

PRICES = """product,month,published,price
Rice,2026-02,2026-03-05,8
Rice,2026-11,2026-12-05,10
Rice,2027-02,2027-03-05,12.5
Beans,2026-02,2026-03-05,5
Beans,2026-11,2026-12-05,4
Beans,2027-02,2027-03-05,4
"""
FORECASTS = """made,month,product,price,warning
2026-12-27,2027-02,Rice,11,yes
2026-12-27,2027-02,Beans,5,yes
"""


class Case(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def save(self, name, text):
        path = self.folder / name
        path.write_text(text, encoding="utf-8")
        return str(path)

    def rows(self, prices=PRICES, forecasts=FORECASTS, jump=10):
        return score.match(
            score.read_forecasts(self.save("forecasts.csv", forecasts)),
            score.read_prices(self.save("prices.csv", prices)),
            Decimal(jump),
        )


class Score(Case):
    def test_errors_and_warnings_match_the_hand_calculation(self):
        rows = self.rows()
        # Rice: |11 - 12.5| / 12.5 = 12%, unchanged 20%, last year 36%.
        self.assertEqual(score.errors(rows[:1], "today"), (1, 12, 20))
        self.assertEqual(score.errors(rows[:1], "year_ago"), (1, 12, 36))
        # Beans: 25%, unchanged 0%, last year 25%. Averages: 18.5%, 10% and 30.5%.
        self.assertEqual(score.errors(rows, "today"), (2, Decimal("18.5"), 10))
        self.assertEqual(score.errors(rows, "year_ago"), (2, Decimal("18.5"), Decimal("30.5")))
        text = score.report(rows, Decimal(10))
        self.assertIn("| Jumps caught | 1 of 1 (100%) |", text)
        self.assertIn("| Warnings that were right | 1 of 2 (50%) |", text)
        self.assertIn("| False alarms | 1 |", text)

    def test_basket_uses_quantities_and_needs_every_item(self):
        basket = {"Rice": Decimal(2), "Beans": Decimal(5)}
        # Actual 2 x 12.5 + 5 x 4 = 45. Forecast 47. Unchanged 40. Last year 41.
        total = score.totals(self.rows(), basket)
        self.assertEqual(
            total, [{"forecast": 47, "actual": 45, "today": 40, "year_ago": 41}]
        )
        self.assertEqual(score.totals(self.rows()[:1], basket), [])

    def test_a_rise_of_exactly_the_threshold_is_a_jump(self):
        for actual, jump in (("11", True), ("10.99", False)):
            rows = self.rows(PRICES.replace("12.5", actual))
            self.assertIs(rows[0]["jump"], jump)

    def test_without_warnings_the_forecast_itself_decides(self):
        rows = self.rows(forecasts="made,month,product,price\n2026-12-27,2027-02,Rice,10.9\n")
        self.assertIs(rows[0]["warned"], False)

    def test_consecutive_jumps_are_one_episode(self):
        def jump(product, month, warned):
            return {"product": product, "month": month, "jump": True, "warned": warned}

        rows = [
            jump("Rice", "2027-01", False),
            jump("Rice", "2026-12", True),
            jump("Rice", "2027-03", False),
            jump("Beans", "2027-02", False),
        ]
        months = [[r["month"] for r in group] for group in score.episodes(rows)]
        self.assertEqual(months, [["2027-02"], ["2026-12", "2027-01"], ["2027-03"]])


class Dates(Case):
    def test_later_publications_cannot_change_the_guesses(self):
        later = (
            "Rice,2026-11,2026-12-28,99\n"
            "Rice,2026-02,2026-12-28,99\n"
            "Rice,2026-12,2027-01-05,99\n"
        )
        before, after = self.rows()[0], self.rows(PRICES + later)[0]
        self.assertEqual(before, after)

    def test_revision_known_on_the_day_is_used(self):
        row = self.rows(PRICES + "Rice,2026-11,2026-12-27,10.5\n")[0]
        self.assertEqual(row["today"], Decimal("10.5"))

    def test_first_published_price_is_the_outcome(self):
        row = self.rows(PRICES + "Rice,2027-02,2027-04-05,20\n")[0]
        self.assertEqual(row["actual"], Decimal("12.5"))

    def test_forecast_made_after_the_result_is_refused(self):
        with self.assertRaisesRegex(ValueError, "already out"):
            self.rows(forecasts=FORECASTS.replace("2026-12-27", "2027-03-05"))

    def test_missing_months_are_left_out_of_that_comparison(self):
        prices = PRICES.replace("Rice,2026-02,2026-03-05,8", "Rice,2026-02,,")
        rows = self.rows(prices)
        self.assertIsNone(rows[0]["year_ago"])
        self.assertEqual(score.errors(rows, "today")[0], 2)
        self.assertEqual(score.errors(rows, "year_ago")[0], 1)

    def test_pending_forecast_is_counted_but_not_scored(self):
        rows = self.rows("\n".join(PRICES.splitlines()[:3]), FORECASTS.rsplit("\n", 2)[0])
        text = score.report(rows, Decimal(10))
        self.assertIn("Forecasts: 1. With a published price: 0.", text)
        self.assertIn("| Jumps caught | 0 of 0 (n/a) |", text)


class Input(Case):
    def test_ambiguous_or_broken_input_is_refused(self):
        cases = [
            (PRICES + "Rice,2026-11,2026-12-05,11\n", FORECASTS, "two prices"),
            (PRICES, FORECASTS + "2026-12-28,2027-02,Rice,12,no\n", "second forecast"),
            (PRICES, FORECASTS.replace("5,yes", "5,"), "every forecast or for none"),
            (PRICES, FORECASTS.replace("Rice", "Corn"), "No prices for 'Corn'"),
            (PRICES.replace("12.5", "-1"), FORECASTS, "above zero"),
            (PRICES.replace("published", "date"), FORECASTS, "missing column published"),
        ]
        for prices, forecasts, message in cases:
            with self.subTest(message), self.assertRaisesRegex(ValueError, message):
                self.rows(prices, forecasts)


if __name__ == "__main__":
    unittest.main()
