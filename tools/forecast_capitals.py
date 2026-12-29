"""Forecast grocery prices in a Brazilian capital from the change seen in all of them.

The rule: next price = latest price in the city x the median one-month change of
the same product across the capitals. Reads the copies saved by conab_prices.py.
"""

import argparse
import csv
import sys
from collections import defaultdict
from datetime import datetime, timezone
from statistics import mean, median

import conab_prices

# Rice, black beans, crystal sugar, coffee, soybean oil and long-life milk.
PRODUCTS = ["4693", "8781", "4218", "4704", "11871", "4998"]
MINIMUM = 4  # Capitals needed before their median counts as a common change.


def shift(month, steps):
    year, number = map(int, month.split("-"))
    year, number = divmod(year * 12 + number - 1 + steps, 12)
    return f"{year:04}-{number + 1:02}"


def tables(copies, products):
    """Return {product: {state: {month: price}}} and the product names.

    Only months after the source changed are used, with the first published price.
    """
    first, names = {}, {}
    for _, rows in copies:
        found = defaultdict(set)
        for row in rows:
            if row["id"] in products and row["month"] >= conab_prices.SERIES_BREAK:
                names[row["id"]] = row["product"]
                found[row["id"], row["uf"], row["month"]].add(float(row["price"]))
        for key, prices in found.items():
            # Two prices for one month say nothing about which one is right.
            first.setdefault(key, prices.pop() if len(prices) == 1 else None)
    prices = {product: defaultdict(dict) for product in products}
    for (product, uf, month), price in first.items():
        if price:
            prices[product][uf][month] = price
    return prices, names


def common_change(states, month):
    """Median change from the month before, or None with too few capitals."""
    before = shift(month, -1)
    changes = [
        months[month] / months[before]
        for months in states.values()
        if month in months and before in months
    ]
    return median(changes) if len(changes) >= MINIMUM else None


def forecast(states, uf, month):
    """Return (latest price, forecast) or None when either cannot be computed."""
    price = states.get(uf, {}).get(month)
    change = common_change(states, month)
    return None if price is None or change is None else (price, price * change)


def backtest(prices, ahead, chosen, last_year=False):
    """Average percentage miss per product: the rule, then an unchanged price.

    With last_year, add the price of the same month one year earlier and keep only
    the forecasts that have one, so that all three answer the same questions.
    """
    result = {}
    for product, states in prices.items():
        misses = []
        for uf, months in states.items():
            if not chosen(uf):
                continue
            for month in sorted(months):
                actual = months.get(shift(month, ahead))
                made = forecast(states, uf, month)
                if not actual or not made:
                    continue
                guesses = [made[1], made[0]]
                if last_year:
                    guesses.append(months.get(shift(month, ahead - 12)))
                if None not in guesses:
                    misses.append([abs(guess - actual) / actual * 100 for guess in guesses])
        if misses:
            result[product] = (len(misses), *(mean(column) for column in zip(*misses)))
    return result


def table(result, names):
    if not result:
        return "No past forecast can be checked."
    size = len(next(iter(result.values())))
    title = ["Product", "Forecasts", "This rule", "Unchanged price", "Same month last year"][: size + 1]
    lines = [title, ["---"] * len(title)]
    for product, (count, *misses) in result.items():
        lines.append([names[product], str(count), *(f"{miss:.2f}%" for miss in misses)])
    counts, *columns = zip(*result.values())
    total = sum(counts)
    evenly = [mean(column) for column in columns]
    weighted = [sum(n * miss for n, miss in zip(counts, column)) / total for column in columns]
    for name, misses in (("products", evenly), ("forecasts", weighted)):
        lines.append([f"Average of the {name}", str(total), *(f"{miss:.2f}%" for miss in misses)])
    return "\n".join(f"| {' | '.join(line)} |" for line in lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("uf", type=str.upper, help="state code, such as ES")
    parser.add_argument("products", nargs="*", help="product IDs")
    parser.add_argument("--ahead", type=int, default=3, help="months after the latest price")
    parser.add_argument("--jump", type=float, default=10, help="rise that counts as a warning, in percent")
    parser.add_argument("--test", action="store_true", help="show past errors instead of a forecast")
    parser.add_argument("--copies", default="prices/conab", help="folder of saved files")
    args = parser.parse_args(argv)
    if args.ahead < 1:
        raise ValueError("--ahead must be at least 1")
    if hasattr(sys.stdout, "reconfigure"):
        # The scorer reads UTF-8. A redirected output can have another encoding on Windows.
        sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    products = args.products or PRODUCTS
    prices, names = tables(conab_prices.load(args.copies), products)
    missing = [p for p in products if args.uf not in prices[p]]
    # Conab does not follow every default product in every capital.
    if missing and (args.products or len(missing) == len(products)):
        raise ValueError(f"No comparable price in {args.uf} for product {', '.join(missing)}")
    if missing:
        skipped = ", ".join(names.get(p, p) for p in missing)
        print(f"Skipped, no price in {args.uf}: {skipped}", file=sys.stderr)
        products = [p for p in products if p not in missing]
        prices = {p: prices[p] for p in products}
    if args.test:
        for last_year in (False, True):
            if last_year:
                print("\nOnly the months that also have a price one year earlier\n")
            print(f"{args.uf}, {args.ahead} months ahead\n")
            print(table(backtest(prices, args.ahead, lambda uf: uf == args.uf, last_year), names))
            print(f"\nOther capitals, {args.ahead} months ahead\n")
            print(table(backtest(prices, args.ahead, lambda uf: uf != args.uf, last_year), names))
        return
    latest = max(month for p in products for month in prices[p][args.uf])
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["made", "month", "product", "price", "warning"])
    for product in products:
        made = forecast(prices[product], args.uf, latest)
        if made is None:
            print(f"No forecast for {names[product]}: a price is missing", file=sys.stderr)
            continue
        rise = (made[1] / made[0] - 1) * 100
        writer.writerow(
            [
                f"{datetime.now(timezone.utc):%Y-%m-%d}",
                shift(latest, args.ahead),
                names[product],
                f"{made[1]:.2f}",
                "yes" if rise >= args.jump else "no",
            ]
        )


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        raise SystemExit(f"error: {error}")
