"""Offline tests. Every price here is invented."""

import gzip
import sys
import tempfile
import unittest
from email.message import Message
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import conab_prices as conab

HEADER = (
    "produto;classificao_produto;id_produto;nom_municipio;cod_ibge;uf;regiao;"
    "ano;mes;dsc_nivel_comercializacao;valor_produto_kg"
)


def line(month, price, product="1", uf="SP", level="VAREJO", kind="TIPO 1"):
    year, number = month.split("-")
    return (
        f"ARROZ   ;{kind};{product};SÃO PAULO-SP   ;3550308 ;{uf} ;SUDESTE;"
        f"{year};{int(number)};{level}   ;{price}"
    )


def file(*lines, encoding="utf-8"):
    return "\r\n".join([HEADER, *lines, ""]).encode(encoding)


def copy(published, *lines):
    return published, conab.parse(file(*lines))


def brief(rows):
    return [(r["month"], r["published"], r["price"], r["note"]) for r in rows]


class Parse(unittest.TestCase):
    def test_both_encodings_and_quoted_separator(self):
        for encoding in ("utf-8", "cp1252"):
            rows = conab.parse(
                file(line("2026-01", "5,14", kind='"A; B"'), encoding=encoding)
            )
            self.assertEqual(rows[0]["city"], "SÃO PAULO-SP")
            self.assertEqual(rows[0]["product"], "ARROZ / A; B")
            self.assertEqual((rows[0]["month"], rows[0]["price"]), ("2026-01", "5.14"))

    def test_only_retail_rows_are_kept(self):
        rows = conab.parse(
            file(line("2026-01", "2,0", level="ATACADO"), line("2026-01", "5,0"))
        )
        self.assertEqual([row["price"] for row in rows], ["5.0"])

    def test_changed_layout_stops_the_import(self):
        for bad in (line("2026-01", "5,0") + ";9", line("2026-01", "1.234,5")):
            with self.assertRaises(ValueError):
                conab.parse(file(bad))

    def test_blank_price_is_a_gap(self):
        rows = conab.parse(file(line("2026-01", "5,0"), line("2026-02", "")))
        self.assertEqual([row["month"] for row in rows], ["2026-01"])


class Series(unittest.TestCase):
    def test_gaps_stay_blank_and_name_their_cause(self):
        rows = conab.series(
            [
                copy("2026-02-01", line("2025-12", "5,0"), line("2026-01", "7,0", "2")),
                copy("2026-05-01", line("2026-03", "6,0")),
            ],
            "SP",
            ["1"],
        )
        self.assertEqual(
            brief(rows),
            [
                ("2025-12", "2026-02-01", "5.0", ""),
                ("2026-01", "", "", "not published"),
                ("2026-02", "", "", "no saved copy"),
                ("2026-03", "2026-05-01", "6.0", ""),
            ],
        )

    def test_revision_keeps_the_first_price_and_date(self):
        rows = conab.series(
            [
                copy("2026-02-01", line("2026-01", "5,0")),
                copy("2026-03-01", line("2026-01", "5,0")),
                copy("2026-04-01", line("2026-01", "5,2")),
            ],
            "SP",
            ["1"],
        )
        self.assertEqual(
            brief(rows),
            [
                ("2026-01", "2026-02-01", "5.0", ""),
                ("2026-01", "2026-04-01", "5.2", "revised"),
            ],
        )

    def test_two_prices_for_one_month_are_not_guessed(self):
        rows = conab.series(
            [copy("2026-02-01", line("2026-01", "10,17"), line("2026-01", "1,53"))],
            "SP",
            ["1"],
        )
        self.assertEqual(rows[0]["price"], "")
        self.assertEqual(rows[0]["note"], "conflicting prices: 1.53 and 10.17")

    def test_series_break_is_marked(self):
        rows = conab.series(
            [copy("2025-12-30", line("2025-08", "5,0"), line("2025-09", "6,0"))], "SP", ["1"]
        )
        self.assertEqual([row["note"] for row in rows], ["", "series break"])

    def test_unknown_product_is_an_error(self):
        with self.assertRaisesRegex(ValueError, "RJ for product 1"):
            conab.series([copy("2026-02-01", line("2026-01", "5,0"))], "RJ", ["1"])


class Fetch(unittest.TestCase):
    def fetch(self, folder, url, data, **headers):
        message = Message()
        for name, value in headers.items():
            message[name.replace("_", "-")] = value
        response = mock.MagicMock(headers=message)
        response.__enter__.return_value = response
        response.read.return_value = data
        with mock.patch("urllib.request.urlopen", return_value=response):
            return conab.fetch(url, folder)

    def test_copies_are_dated_by_the_publisher(self):
        old, new = file(line("2025-01", "5,0")), file(line("2026-01", "6,0"))
        with tempfile.TemporaryDirectory() as folder:
            self.fetch(folder, conab.URL, new, last_modified="Sun, 27 Dec 2026 12:00:27 GMT")
            self.fetch(
                folder,
                "https://web.archive.org/web/x",
                gzip.compress(old),
                last_modified="Mon, 28 Dec 2026 00:00:00 GMT",
                x_archive_orig_last_modified="Tue, 30 Dec 2025 11:00:17 GMT",
            )
            copies = conab.load(folder)
        self.assertEqual([published for published, _ in copies], ["2025-12-30", "2026-12-27"])
        self.assertEqual(copies[0][1][0]["price"], "5.0")

    def test_undated_or_unreadable_file_is_not_saved(self):
        good = file(line("2026-01", "5,0"))
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, "no publication date"):
                self.fetch(
                    folder,
                    "https://web.archive.org/web/x",
                    good,
                    last_modified="Mon, 28 Dec 2026 00:00:00 GMT",
                )
            with self.assertRaises(ValueError):
                self.fetch(
                    folder, conab.URL, file(), last_modified="Sun, 27 Dec 2026 12:00:27 GMT"
                )
            self.assertEqual(list(Path(folder).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
