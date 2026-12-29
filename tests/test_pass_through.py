"""Offline tests. Every price here is invented."""

import gzip
import math
import random
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import pass_through as tool

HEADER = (
    "id_ano_comercializacao;id_mes_comercializacao;municipio_origem_produto;dsc_ceasa;"
    "dsc_produto;qtd_comercializada_kg;valor_comercializado"
)


def sale(month, kilos, value, variety="TOMATE", market="CEASA/ES - VITORIA"):
    return f"2025;{month};ORIGIN   ;{market}   ;{variety}   ;{kilos};{value}\n"


def read(*lines):
    return tool.read_ceasa(iter([HEADER + "\n", *lines]))


def invented_rows(effects, regions=("A", "B", "C"), months=60, noise=0.0):
    """Shop changes made from known effects, with a different average in each region."""
    dice, rows = random.Random(1), []
    for number, region in enumerate(regions):
        market = [dice.uniform(-0.3, 0.3) for _ in range(months + tool.LAGS)]
        for month in range(tool.LAGS, months):
            xs = [market[month - lag] for lag in range(tool.LAGS)]
            y = 0.01 * number + sum(a * b for a, b in zip(effects, xs)) + dice.gauss(0, noise)
            rows.append((region, 24000 + month, xs, y))
    return rows


class ReadCeasa(unittest.TestCase):
    def test_adds_origins_and_reads_brazilian_numbers(self):
        sales = read(sale(1, 1000, "2.500,50"), sale(1, 500, "499,50"))
        january = tool.month_number("202501")
        self.assertEqual(sales[("Tomato", "3201")]["TOMATE"][january], [1500, 3000.0])

    def test_ignores_other_markets_and_other_foods(self):
        names = ("BATATA DOCE", "MACARRAO", "TOMATE CEREJA", "CEBOLAO", "ABACAXI")
        self.assertEqual(read(*(sale(1, 9, "9,0", name) for name in names)), {})
        self.assertEqual(read(sale(1, 9, "9,0", market="CEASA/ES - COLATINA")), {})

    def test_refuses_a_cut_file(self):
        with self.assertRaisesRegex(ValueError, "Line 3 is incomplete"):
            read(sale(1, 9, "9,0"), "2025;1;ORIG")


class WholesaleChanges(unittest.TestCase):
    def test_a_new_mix_of_varieties_is_not_a_price_change(self):
        varieties = {
            "CHEAP": {1: [9000, 9000], 2: [1000, 1000]},
            "DEAR": {1: [1000, 5000], 2: [9000, 45000]},
        }
        self.assertAlmostEqual(tool.wholesale_changes(varieties, Counter())[2], 0)

    def test_leaves_out_and_counts_small_months_and_impossible_jumps(self):
        dropped = Counter()
        varieties = {"A": {1: [2000, 2000], 2: [2000, 20000], 3: [10, 10]}}
        self.assertEqual(tool.wholesale_changes(varieties, dropped), {})
        self.assertEqual(dropped["jumps of more than five times"], 1)
        self.assertEqual(dropped["months with little trade"], 1)

    def test_a_missing_month_gives_no_change(self):
        varieties = {"A": {1: [2000, 2000], 3: [2000, 4000]}}
        dropped = Counter()
        self.assertEqual(tool.wholesale_changes(varieties, dropped), {})
        self.assertFalse(dropped)


class ShopPrices(unittest.TestCase):
    def test_reads_percentages_and_skips_marks(self):
        serie = {"202501": "10.00", "202502": "...", "202503": "-", "202504": "-26.14"}
        answer = [{"resultados": [{"series": [{"localidade": {"id": "3201"}, "serie": serie}]}]}]
        changes = tool.shop_changes(answer)["3201"]
        self.assertEqual(
            sorted(changes), [tool.month_number("202501"), tool.month_number("202504")]
        )
        self.assertAlmostEqual(math.exp(changes[tool.month_number("202504")]), 0.7386)

    def test_carries_a_price_both_ways_and_stops_at_a_gap(self):
        changes = {6: math.log(2), 5: math.log(1.1), 4: math.log(2), 2: 0.1}
        levels = tool.shop_levels({5: 11.0}, changes)
        self.assertEqual({m: round(p, 6) for m, p in levels.items()}, {6: 22, 5: 11, 4: 10, 3: 5})

    def test_uses_the_average_of_the_months_with_a_price(self):
        """The index stays still, so prices of 4 and 6 mean a level of 5."""
        levels = tool.shop_levels({2: 4.0, 3: 6.0}, {2: 0.0, 3: 0.0, 4: 0.0})
        self.assertEqual(levels, {1: 5, 2: 5, 3: 5, 4: 5})

    def test_a_price_newer_than_the_index_is_left_out(self):
        self.assertEqual(tool.shop_levels({3: 4.0, 4: 9.0}, {3: 0.0}), {2: 4, 3: 4})
        self.assertEqual(tool.shop_levels({4: 9.0}, {3: 0.0}), {})

    def test_first_published_price_of_a_month_stays(self):
        row = {"id": "4667", "uf": "ES", "month": "2025-09", "price": "5"}
        old = {**row, "month": "2025-08"}
        copies = [("2025-12-30", [row, old]), ("2026-12-27", [{**row, "price": "7"}])]
        self.assertEqual(
            tool.shop_prices("Tomato", copies), {"3201": {tool.month_number("202509"): 5.0}}
        )

    def test_prices_in_reais_follow_the_shop_and_the_market(self):
        """The Ceasa price rises from 2 to 3 and the shop price from 4 to 5."""
        months = [tool.month_number("202501") + n for n in range(9)]
        market = {m: [2000, 4000 if n < 5 else 6000] for n, m in enumerate(months)}
        sales = {("Tomato", "3201"): {"TOMATE": market}}
        shop = {"3201": {m: math.log(5 / 4) if n == 5 else 0.0 for n, m in enumerate(months)}}
        wholesale = {"3201": tool.wholesale_changes(sales[("Tomato", "3201")], Counter())}
        prices = {"3201": {months[-1]: 5.0}}
        rows, shares = tool.in_reais("Tomato", sales, shop, wholesale, prices)
        moved = [(xs[0], y) for _, month, xs, y in rows if month == months[5]]
        self.assertAlmostEqual(moved[0][0], 1)
        self.assertAlmostEqual(moved[0][1], 1)
        self.assertAlmostEqual(shares[0], (5 * 2 + 4 * 3) / (5 * 4 + 4 * 5))


class Fit(unittest.TestCase):
    def test_finds_known_effects_whatever_the_regional_average(self):
        quarters = tool.add_up(invented_rows([0.4, 0.2, 0.1, 0.0]))
        for found, known in zip(tool.fit(quarters, quarters), [0.4, 0.2, 0.1, 0.0]):
            self.assertAlmostEqual(found, known)

    def test_tells_rises_from_falls(self):
        rows = [
            (region, month, xs, sum(0.5 * max(x, 0) + 0.1 * min(x, 0) for x in xs))
            for region, month, xs, _ in invented_rows([0, 0, 0, 0])
        ]
        quarters = tool.add_up(tool.split(rows))
        both = tool.fit(quarters, quarters)
        self.assertAlmostEqual(sum(both[: tool.LAGS]), 2.0)
        self.assertAlmostEqual(sum(both[tool.LAGS :]), 0.4)

    def test_the_range_holds_the_true_value_and_repeats(self):
        quarters = tool.add_up(invented_rows([0.4, 0.2, 0.1, 0.0], noise=0.05))
        low, high = tool.interval(quarters, sum, 200)
        self.assertTrue(low < 0.7 < high)
        self.assertLess(high - low, 0.3)
        self.assertEqual((low, high), tool.interval(quarters, sum, 200))


class Checks(unittest.TestCase):
    def test_future_prices_come_first(self):
        wholesale = {"A": {1: 0.1, 2: 0.2, 3: 0.3}}
        rows = [("A", 1, [0.1], 9), ("A", 2, [0.2], 9)]
        self.assertEqual(tool.with_future(rows, wholesale), [("A", 1, [0.2, 0.3, 0.1], 9)])

    def test_the_local_part_drops_what_everyone_shares(self):
        rows = [(name, 1, [0.5 + n], 2.0 + n) for n, name in enumerate("ABCDE")]
        local = tool.local_part(rows)
        self.assertEqual(
            [(round(xs[0], 6), round(y, 6)) for _, _, xs, y in local],
            [(n, n) for n in range(-2, 3)],
        )
        self.assertEqual(tool.local_part(rows[:4]), [])


class Fetch(unittest.TestCase):
    def test_keeps_a_saved_market_file_and_refuses_a_cut_one(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            whole = gzip.compress(HEADER.encode() * 500)

            def cut(url, path):
                partial = path.with_suffix(".part")
                partial.write_bytes(whole[: len(whole) // 2])
                return partial

            with mock.patch.object(tool, "download", cut), self.assertRaises(EOFError):
                tool.fetch(folder)
            self.assertFalse((folder / "ceasa.txt.gz").exists())

            (folder / "ceasa.txt.gz").write_bytes(whole)
            with mock.patch.object(tool, "download", side_effect=OSError("offline")):
                with self.assertRaisesRegex(OSError, "offline"):
                    tool.fetch(folder)
            self.assertEqual((folder / "ceasa.txt.gz").read_bytes(), whole)


if __name__ == "__main__":
    unittest.main()
