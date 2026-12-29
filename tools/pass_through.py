"""Measure how much of a wholesale price change reaches the shop in Brazilian cities.

Wholesale prices come from the Ceasa markets (Conab) and shop prices from the
consumer price index (IBGE), region by region. Standard library only.
See docs/pass-through.md for the sources, the rule and the limits.
"""

import argparse
import gzip
import json
import math
import random
import re
import shutil
import sys
import time
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from statistics import mean, median

import conab_prices

# Conab's own address is the part after "id_/". It answers the same file, updated.
CEASA_URL = (
    "https://web.archive.org/web/20260107032255id_/"
    "https://portaldeinformacoes.conab.gov.br/downloads/arquivos/ProhortMensal.txt"
)
IBGE_URL = "https://servicodados.ibge.gov.br/api/v3/agregados/7060/periodos/{}/variaveis/63?"
# Product: IBGE category, first words in the Ceasa file, Conab retail ID sold by the kilo.
PRODUCTS = {
    "Tomato": ("7212", "TOMATE", "4667"),
    "Potato": ("7202", "BATATA", "5521"),
    "Onion": ("7215", "CEBOLA", "11867"),
    "Carrot": ("7216", "CENOURA", "5527"),
    "Apple": ("7266", "MACA", "4650"),
    "Banana, nanica": ("7258", "BANANA NANICA", None),
    "Banana, prata": ("7260", "BANANA PRATA", None),
    "Papaya": ("7267", "MAMAO", None),
    "Watermelon": ("7270", "MELANCIA", None),
    "Lettuce": ("7242", "ALFACE", None),
    "Cabbage": ("7248", "REPOLHO", None),
}
# Other foods and small specialty items that share the first word.
NOT_THE_SAME = re.compile("DOCE|YACON|CEREJA|SWEET|BABY|PINGO")
# Ceasa market: IBGE region code and state.
MARKETS = {
    "CEAGESP - SAO PAULO": ("3501", "SP"),
    "CEASA/RJ - RIO DE JANEIRO": ("3301", "RJ"),
    "CEASAMINAS - BELO HORIZONTE": ("3101", "MG"),
    "CEASA/ES - VITORIA": ("3201", "ES"),
    "CEASA/PR - CURITIBA": ("4101", "PR"),
    "CEASA/RS - PORTO ALEGRE": ("4301", "RS"),
    "CEASA/CE - FORTALEZA": ("2301", "CE"),
    "CEASA/PE - RECIFE": ("2601", "PE"),
    "CEASA/GO - GOIANIA": ("5208707", "GO"),
    "CEASA/DF - BRASILIA": ("5300108", "DF"),
    "CEASA/AC - RIO BRANCO": ("1200401", "AC"),
}
FIRST = "202201"
LAGS = 4  # The same month and the three before it.
MIN_KG = 1000
MAX_JUMP = math.log(5)


def month_number(text):
    """Turn 202511 into a count of months, so that months can be subtracted."""
    return int(text[:4]) * 12 + int(text[4:6]) - 1


def download(url, path):
    request = urllib.request.Request(url, headers={"User-Agent": "PriceCast"})
    partial = path.with_suffix(".part")
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                with open(partial, "wb") as output:
                    shutil.copyfileobj(response, output)
            return partial
        except OSError:
            if attempt == 2:
                raise
            time.sleep(5)


def fetch(folder, url=CEASA_URL):
    """Save the wholesale file and one shop series per product."""
    folder.mkdir(parents=True, exist_ok=True)
    market = folder / "ceasa.txt.gz"
    if market.exists():
        print(f"Keeping {market}. Delete it to download it again.", file=sys.stderr)
    else:
        print("Saving the Ceasa file. The Internet Archive can take ten minutes.", file=sys.stderr)
        partial = download(url, market)
        with open(partial, "rb") as saved:
            zipped = saved.read(2) == b"\x1f\x8b"
        if not zipped:
            with open(partial, "rb") as source, gzip.open(f"{partial}.gz", "wb") as output:
                shutil.copyfileobj(source, output)
            Path(f"{partial}.gz").replace(partial)
        with gzip.open(partial) as saved:  # A cut file fails here instead of giving wrong numbers.
            while saved.read(1 << 20):
                pass
        partial.replace(market)
    for category, _, _ in PRODUCTS.values():
        query = {"localidades": "N7[all]|N6[all]", "classificacao": f"315[{category}]"}
        address = IBGE_URL.format(f"{FIRST}-{date.today():%Y%m}") + urllib.parse.urlencode(query)
        partial = download(address, folder / f"ibge-{category}.json")
        shop_changes(json.loads(partial.read_text("utf-8")))
        partial.replace(folder / f"ibge-{category}.json")
        time.sleep(1)


def product_of(variety):
    if NOT_THE_SAME.search(variety):
        return None
    for product, (_, words, _) in PRODUCTS.items():
        if variety == words or variety.startswith(f"{words} "):
            return product
    return None


def read_ceasa(lines):
    """Return {(product, region): {variety: {month: [kilos, reais]}}}."""
    header = [cell.strip() for cell in next(lines).split(";")]
    place = {name: header.index(name) for name in header}
    sales, known = {}, {}
    for number, line in enumerate(lines, 2):
        cells = line.split(";")
        if len(cells) != len(header):
            raise ValueError(f"Line {number} is incomplete. Fetch the file again.")
        market = MARKETS.get(cells[place["dsc_ceasa"]].strip())
        variety = cells[place["dsc_produto"]].strip()
        if variety not in known:
            known[variety] = product_of(variety)
        if not market or not known[variety]:
            continue
        year, month = cells[place["id_ano_comercializacao"]], cells[place["id_mes_comercializacao"]]
        months = sales.setdefault((known[variety], market[0]), {}).setdefault(variety, {})
        total = months.setdefault(int(year) * 12 + int(month) - 1, [0, 0.0])
        total[0] += int(cells[place["qtd_comercializada_kg"]])
        total[1] += float(cells[place["valor_comercializado"]].replace(".", "").replace(",", "."))
    return sales


def wholesale_changes(varieties, dropped):
    """Return {month: log change}, comparing each variety only with itself."""
    kilos = Counter()
    for months in varieties.values():
        for month, (weight, _) in months.items():
            kilos[month] += weight
    changes = {}
    for month in kilos:
        if kilos[month] < MIN_KG:
            dropped["months with little trade"] += 1
            continue
        if kilos[month - 1] < MIN_KG:
            continue
        total = weights = 0
        for months in varieties.values():
            (now, value), (before, old) = months.get(month, (0, 0)), months.get(month - 1, (0, 0))
            if min(now, value, before, old) <= 0:
                continue
            change = math.log(value / now) - math.log(old / before)
            if abs(change) > MAX_JUMP:
                dropped["jumps of more than five times"] += 1
                continue
            total += change * (now + before) / 2
            weights += (now + before) / 2
        if weights:
            changes[month] = total / weights
    return changes


def shop_changes(answer):
    """Return {region code: {month: log change}} from an IBGE answer."""
    regions = {}
    for series in answer[0]["resultados"][0]["series"]:
        changes = regions.setdefault(series["localidade"]["id"], {})
        for month, percent in series["serie"].items():
            if re.fullmatch(r"-?\d+(\.\d+)?", percent):
                changes[month_number(month)] = math.log(1 + float(percent) / 100)
    return regions


def join(shop, wholesale):
    """Return one row per region and month: region, month, wholesale changes, shop change."""
    rows = []
    for region, changes in shop.items():
        market = wholesale.get(region, {})
        for month, change in changes.items():
            causes = [market.get(month - lag) for lag in range(LAGS)]
            if None not in causes:
                rows.append((region, month, causes, change))
    return rows


def split(rows):
    """Put rises and falls in the wholesale market in separate columns."""
    return [
        (region, month, [max(x, 0) for x in xs] + [min(x, 0) for x in xs], y)
        for region, month, xs, y in rows
    ]


def add_up(rows):
    """Sums per calendar quarter and region. They are enough to fit any mix of quarters."""
    quarters = defaultdict(dict)
    for region, month, xs, y in rows:
        cells = [*xs, y]
        size = len(cells)
        count, sums, products = quarters[month // 3].setdefault(
            region, ([0], [0.0] * size, [[0.0] * size for _ in cells])
        )
        count[0] += 1
        for i, a in enumerate(cells):
            sums[i] += a
            for j, b in enumerate(cells):
                products[i][j] += a * b
    return quarters


def fit(quarters, chosen):
    """Least squares with one average per region. Returns one number per column."""
    regions = {}
    for quarter in chosen:
        for region, (count, sums, products) in quarters[quarter].items():
            old = regions.get(region)
            if old:
                regions[region] = (
                    old[0] + count[0],
                    [a + b for a, b in zip(old[1], sums)],
                    [[a + b for a, b in zip(r, s)] for r, s in zip(old[2], products)],
                )
            else:
                regions[region] = (count[0], sums, products)
    size = len(next(iter(regions.values()))[1])
    table = [
        [sum(p[i][j] - s[i] * s[j] / n for n, s, p in regions.values()) for j in range(size)]
        for i in range(size - 1)
    ]
    for i in range(size - 1):
        pivot = max(range(i, size - 1), key=lambda r: abs(table[r][i]))
        table[i], table[pivot] = table[pivot], table[i]
        for r in range(size - 1):
            if r != i:
                factor = table[r][i] / table[i][i]
                table[r] = [a - factor * b for a, b in zip(table[r], table[i])]
    return [table[i][-1] / table[i][i] for i in range(size - 1)]


def interval(quarters, measure, draws):
    """95% range when whole quarters are drawn again, all regions together."""
    dice, names = random.Random(7), sorted(quarters)
    found = sorted(measure(fit(quarters, dice.choices(names, k=len(names)))) for _ in range(draws))
    return found[int(0.025 * draws)], found[int(0.975 * draws)]


def shop_levels(prices, changes):
    """Follow the price index, at the average level of the months with a price per kilo.

    Conab may be one month ahead of IBGE. A price without its index is left out.
    """
    if not prices.keys() & changes.keys():
        return {}
    last = max(prices.keys() & changes.keys())
    index, month = {last: 1.0}, last
    while month in changes:
        index[month - 1] = index[month] / math.exp(changes[month])
        month -= 1
    month = last + 1
    while month in changes:
        index[month] = index[month - 1] * math.exp(changes[month])
        month += 1
    level = mean(price / index[month] for month, price in prices.items() if month in index)
    return {month: level * value for month, value in index.items()}


def shop_prices(product, copies):
    """Return {region: {month: reais per kilo}}. The first published price of a month stays."""
    regions = {uf: region for region, uf in MARKETS.values()}
    known = defaultdict(dict)
    for _, prices in copies:
        for row in prices:
            if row["id"] == PRODUCTS[product][2] and row["uf"] in regions:
                if row["month"] >= conab_prices.SERIES_BREAK:
                    month = month_number(row["month"].replace("-", ""))
                    known[regions[row["uf"]]].setdefault(month, float(row["price"]))
    return known


def in_reais(product, sales, shop, wholesale, prices):
    """Return the same rows as join, in reais per kilo, and the Ceasa share of the shop price."""
    rows, shares = [], []
    for region in sorted(prices.keys() & wholesale.keys()):
        levels = shop_levels(prices[region], shop[region])
        totals = defaultdict(lambda: [0, 0.0])
        for months in sales[(product, region)].values():
            for month, (weight, value) in months.items():
                totals[month][0] += weight
                totals[month][1] += value
        market = {m: value / weight for m, (weight, value) in totals.items() if weight >= MIN_KG}
        both = sorted(levels.keys() & market.keys())
        if not both:
            continue
        shares.append(sum(market[m] for m in both) / sum(levels[m] for m in both))
        moves = {
            month: market[month - 1] * (math.exp(change) - 1)
            for month, change in wholesale[region].items()
            if month - 1 in market
        }
        steps = {m: levels[m] - levels[m - 1] for m in levels if m - 1 in levels}
        rows += join({region: steps}, {region: moves})
    return rows, shares


def total(rows):
    quarters = add_up(rows)
    return sum(fit(quarters, quarters)[-LAGS:])


def with_future(rows, wholesale):
    """Add the Ceasa changes of the next two months, which cannot move today's shop price."""
    output = []
    for region, month, xs, y in rows:
        ahead = [wholesale[region].get(month + step) for step in (1, 2)]
        if None not in ahead:
            output.append((region, month, ahead + xs, y))
    return output


def local_part(rows, enough=5):
    """Take away what all regions had in common in each month."""
    months, output = defaultdict(list), []
    for row in rows:
        months[row[1]].append(row)
    for month, group in months.items():
        if len(group) >= enough:
            size = len(group)
            common = [sum(column) / size for column in zip(*(xs for _, _, xs, _ in group))]
            usual = sum(y for *_, y in group) / size
            for region, _, xs, y in group:
                output.append((region, month, [a - b for a, b in zip(xs, common)], y - usual))
    return output


def prepare(folder, dropped):
    """Yield product, sales, shop changes, wholesale changes and joined rows."""
    with gzip.open(folder / "ceasa.txt.gz", "rt", encoding="cp1252") as lines:
        sales = read_ceasa(lines)
    for product, (category, _, _) in PRODUCTS.items():
        shop = shop_changes(json.loads((folder / f"ibge-{category}.json").read_text("utf-8")))
        wholesale = {
            region: wholesale_changes(varieties, dropped)
            for (name, region), varieties in sales.items()
            if name == product
        }
        rows = join(shop, wholesale)
        if not rows:
            raise ValueError(f"{product}: no month with both prices. Fetch the files again.")
        yield product, sales, shop, wholesale, rows


def show(title, rows):
    print("|", " | ".join(title), "|")
    print("|", " | ".join("---" for _ in title), "|")
    for row in rows:
        print("|", " | ".join(row), "|")
    print()


def report(folder, copies, draws=1000):
    dropped, percent, direction, reais = Counter(), [], [], []
    for product, sales, shop, wholesale, rows in prepare(folder, dropped):
        quarters = add_up(rows)
        effects = fit(quarters, quarters)
        low, high = interval(quarters, sum, draws)
        numbers = [f"{value:.2f}" for value in (effects[0], effects[1], sum(effects))]
        regions = len({row[0] for row in rows})
        percent.append(
            [product, f"{regions}", f"{len(rows)}", *numbers, f"{low:.2f} to {high:.2f}"]
        )

        quarters = add_up(split(rows))
        both = fit(quarters, quarters)

        def gap(numbers):
            return sum(numbers[LAGS:]) - sum(numbers[:LAGS])

        low, high = interval(quarters, gap, draws)
        numbers = [f"{sum(both[:LAGS]):.2f}", f"{sum(both[LAGS:]):.2f}", f"{gap(both):+.2f}"]
        direction.append([product, *numbers, f"{low:+.2f} to {high:+.2f}"])

        if PRODUCTS[product][2] and copies:
            prices = shop_prices(product, copies)
            rows, shares = in_reais(product, sales, shop, wholesale, prices)
            if not rows:
                print(f"{product}: no month with a price per kilo and an index", file=sys.stderr)
                continue
            low, high = interval(add_up(rows), sum, draws)
            alone = []
            for month in set().union(*prices.values()):
                one = {r: {month: known[month]} for r, known in prices.items() if month in known}
                alone.append(total(in_reais(product, sales, shop, wholesale, one)[0]))
            numbers = [f"{len(shares)}", f"{median(shares):.0%}", f"{total(rows):.2f}"]
            ranges = [f"{low:.2f} to {high:.2f}", f"{min(alone):.2f} to {max(alone):.2f}"]
            reais.append([product, *numbers, *ranges])
    title = ["Ceasa price moves 1%", "Regions", "Rows", "Same month", "Next month", "Four months"]
    show([*title, "95% range"], percent)
    show(["Four months, %", "Rise", "Fall", "Fall minus rise", "95% range"], direction)
    if reais:
        title = ["Ceasa price moves R$1", "Regions", "Ceasa share of shop price", "Four months, R$"]
        show([*title, "95% range", "With shop prices of one month only"], reais)
    print("Left out:", ", ".join(f"{n} {name}" for name, n in sorted(dropped.items())) or "nothing")


def check(folder, draws=1000):
    """Try to break the result."""
    table = []
    for product, _, _, wholesale, rows in prepare(folder, Counter()):
        ahead = add_up(with_future(rows, wholesale))
        low, high = interval(ahead, lambda numbers: sum(numbers[:2]), draws)
        without = [total([r for r in rows if r[0] != name]) for name in {r[0] for r in rows}]
        local = local_part(rows)
        table.append(
            [
                product,
                f"{total(rows):.2f}",
                f"{sum(fit(ahead, ahead)[:2]):+.2f} ({low:+.2f} to {high:+.2f})",
                f"{min(without):.2f} to {max(without):.2f}",
                f"{total(local):.2f}" if local else "too few regions",
            ]
        )
    future = "Next two months, should be 0 (95% range)"
    title = ["Four months, %", "All", future, "Leaving one region out"]
    show([*title, "Only what is particular to the city"], table)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["fetch", "report", "check"])
    parser.add_argument("--folder", type=Path, default=Path("prices/ceasa"))
    parser.add_argument("--conab", type=Path, default=Path("prices/conab"))
    options = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if options.command == "fetch":
        fetch(options.folder)
    elif options.command == "check":
        check(options.folder)
    else:
        copies = conab_prices.load(options.conab) if any(options.conab.glob("*.txt.gz")) else []
        report(options.folder, copies)


if __name__ == "__main__":
    main()
