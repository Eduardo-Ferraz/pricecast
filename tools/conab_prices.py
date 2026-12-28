"""Build monthly retail food prices for a Brazilian state capital from Conab files.

Conab publishes one file with the latest 12 months, so older months disappear.
This tool keeps dated copies of that file and joins them into one series.
Standard library only. See docs/conab-prices.md for the source, terms and limits.
"""

import argparse
import csv
import gzip
import io
import re
import sys
import urllib.request
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

URL = "https://portaldeinformacoes.conab.gov.br/downloads/arquivos/PrecosMensalMunicipio.txt"
# Rice, coffee, refined sugar, soybean oil and beef (topside).
DEFAULT_PRODUCTS = ["4693", "4704", "4222", "11871", "4283"]
# From this month on, Conab retail prices follow another survey.
SERIES_BREAK = "2025-09"
FIELDS = [
    "product_id",
    "product",
    "city",
    "unit",
    "currency",
    "month",
    "published",
    "price",
    "note",
]


def parse(data):
    """Return the retail rows of a Conab file as dictionaries."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        text = data.decode("cp1252")
    reader = csv.reader(io.StringIO(text), delimiter=";")
    header = [cell.strip() for cell in next(reader)]
    rows = []
    for number, cells in enumerate(reader, 2):
        if not cells:
            continue
        if len(cells) != len(header):
            raise ValueError(f"Line {number} has {len(cells)} columns, not {len(header)}")
        row = dict(zip(header, (cell.strip() for cell in cells)))
        if row["dsc_nivel_comercializacao"] != "VAREJO":
            continue
        price = row["valor_produto_kg"]
        if not price:
            continue
        if not re.fullmatch(r"\d+(,\d+)?", price):
            raise ValueError(f"Line {number} has an unreadable price: {price!r}")
        rows.append(
            {
                "id": row["id_produto"],
                "product": f"{row['produto']} / {row['classificao_produto']}",
                "city": row["nom_municipio"],
                "uf": row["uf"],
                "month": f"{int(row['ano']):04}-{int(row['mes']):02}",
                "price": price.replace(",", "."),
            }
        )
    if not rows:
        raise ValueError("No retail prices in this file")
    return rows


def fetch(url, folder):
    """Save a compressed copy named after the time the file was published."""
    request = urllib.request.Request(url, headers={"User-Agent": "PriceCast"})
    with urllib.request.urlopen(request, timeout=120) as response:
        data = response.read()
        # The Internet Archive reports the publisher's date in its own header.
        stamp = response.headers.get("x-archive-orig-last-modified")
        if not stamp and "web.archive.org" not in url:
            stamp = response.headers.get("last-modified")
    if not stamp:
        raise ValueError("The server gave no publication date for this file")
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    parse(data)
    published = parsedate_to_datetime(stamp).astimezone(timezone.utc)
    path = Path(folder) / f"{published:%Y%m%dT%H%M%SZ}.txt.gz"
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_bytes(gzip.compress(data, mtime=0))
    return path


def load(folder):
    """Return (publication date, retail rows) for every saved copy, oldest first."""
    copies = []
    for path in sorted(Path(folder).glob("*.txt.gz")):
        stamp = datetime.strptime(path.name, "%Y%m%dT%H%M%SZ.txt.gz")
        copies.append((f"{stamp:%Y-%m-%d}", parse(gzip.decompress(path.read_bytes()))))
    if not copies:
        raise ValueError(f"No saved copies in {folder}. Run fetch first.")
    return copies


def months(first, last):
    year, month = map(int, first.split("-"))
    while (value := f"{year:04}-{month:02}") <= last:
        yield value
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)


def series(copies, uf, products):
    """Join saved copies. Revisions add rows and gaps stay blank."""
    covered = {row["month"] for _, rows in copies for row in rows}
    names, city, history = {}, None, {}
    for published, rows in copies:
        found = {}
        for row in rows:
            if row["uf"] == uf and row["id"] in products:
                names[row["id"]], city = row["product"], row["city"]
                found.setdefault((row["id"], row["month"]), set()).add(row["price"])
        for key, prices in found.items():
            if len(prices) == 1:
                value = (prices.pop(), "")
            else:
                listed = " and ".join(sorted(prices, key=float))
                value = ("", f"conflicting prices: {listed}")
            seen = history.setdefault(key, [])
            if not seen or seen[-1][1:] != value:
                seen.append((published, *value))
    missing = [product for product in products if product not in names]
    if missing:
        raise ValueError(f"No retail price in {uf} for product {', '.join(missing)}")
    output = []
    for product in products:
        for month in months(min(covered), max(covered)):
            gap = "not published" if month in covered else "no saved copy"
            entries = history.get((product, month), [("", "", gap)])
            for index, (published, price, note) in enumerate(entries):
                notes = [note] if note else []
                if index:
                    notes.append("revised")
                if month == SERIES_BREAK:
                    notes.append("series break")
                output.append(
                    dict(
                        zip(
                            FIELDS,
                            [
                                product,
                                names[product],
                                city,
                                "kg as labeled",
                                "BRL",
                                month,
                                published,
                                price,
                                "; ".join(notes),
                            ],
                        )
                    )
                )
    return output


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--copies", default="prices/conab", help="folder of saved files")
    commands = parser.add_subparsers(dest="command", required=True)
    command = commands.add_parser("fetch", help="save the current or an archived file")
    command.add_argument("url", nargs="?", default=URL)
    command = commands.add_parser("products", help="list the products sold in a capital")
    command.add_argument("uf", type=str.upper, help="state code, such as SP")
    command = commands.add_parser("series", help="print the joined prices as CSV")
    command.add_argument("uf", type=str.upper, help="state code, such as SP")
    command.add_argument("products", nargs="*", help="product IDs")
    args = parser.parse_args(argv)
    try:
        if args.command == "fetch":
            print(fetch(args.url, args.copies))
            return
        copies = load(args.copies)
        # Force UTF-8 and plain newlines so the CSV is the same on every system.
        sys.stdout.reconfigure(encoding="utf-8", newline="\n")
        if args.command == "products":
            found = {}
            for _, rows in copies:
                for row in rows:
                    if row["uf"] == args.uf:
                        found.setdefault((row["product"], row["id"]), set()).add(row["month"])
            for (name, product), seen in sorted(found.items()):
                print(f"{product}\t{name}\t{len(seen)} months, {min(seen)} to {max(seen)}")
            if not found:
                raise ValueError(f"No retail prices for {args.uf}")
            return
        products = list(dict.fromkeys(args.products or DEFAULT_PRODUCTS))
        writer = csv.DictWriter(sys.stdout, FIELDS, lineterminator="\n")
        rows = series(copies, args.uf, products)
        writer.writeheader()
        writer.writerows(rows)
    except (OSError, ValueError) as error:
        sys.exit(f"error: {error}")


if __name__ == "__main__":
    main()
