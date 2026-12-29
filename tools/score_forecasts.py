"""Score dated price forecasts against two simple guesses.

The guesses are the latest known price and the price in the same month last year.
Only prices published by the day of the forecast count as known.
Standard library only. See docs/score-forecasts.md for the file formats.
"""

import argparse
import csv
import re
import sys
from collections import defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation

GUESSES = {"today": "Unchanged price", "year_ago": "Same month last year"}


def number(text, where):
    try:
        value = Decimal(text)
    except InvalidOperation:
        value = Decimal(0)
    if not value.is_finite() or value <= 0:
        raise ValueError(f"{where}: {text!r} is not a price or quantity above zero")
    return value


def month(text, where):
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", text):
        raise ValueError(f"{where}: {text!r} is not a month such as 2027-02")
    return text


def day(text, where):
    if not re.fullmatch(r"\d{4}-\d\d-\d\d", text):
        raise ValueError(f"{where}: {text!r} is not a date such as 2026-12-27")
    return date.fromisoformat(text)


def read(path, columns):
    """Yield (place in the file, row) and require the named columns."""
    with open(path, encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        missing = [name for name in columns if name not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"{path}: missing column {', '.join(missing)}")
        for row in reader:
            yield f"{path}, line {reader.line_num}", {
                name: (value or "").strip() for name, value in row.items() if name
            }


def read_prices(path):
    """Return {product: {month: [(publication date, price), ...]}}, oldest first."""
    prices = defaultdict(lambda: defaultdict(dict))
    for where, row in read(path, ["product", "month", "published", "price"]):
        if not row["price"]:
            continue
        price = number(row["price"], where)
        versions = prices[row["product"]][month(row["month"], where)]
        if versions.setdefault(day(row["published"], where), price) != price:
            raise ValueError(f"{where}: two prices for the same product, month and date")
    return {
        product: {when: sorted(versions.items()) for when, versions in months.items()}
        for product, months in prices.items()
    }


def read_forecasts(path):
    forecasts, seen = [], set()
    for where, row in read(path, ["made", "month", "product", "price"]):
        key = row["product"], month(row["month"], where)
        if key in seen:
            raise ValueError(f"{where}: second forecast for {key[0]} in {key[1]}")
        seen.add(key)
        warning = row.get("warning", "").lower()
        if warning not in ("", "yes", "no"):
            raise ValueError(f"{where}: warning must be yes or no")
        forecasts.append(
            {
                "made": day(row["made"], where),
                "month": row["month"],
                "product": row["product"],
                "forecast": number(row["price"], where),
                "warning": warning,
            }
        )
    if not forecasts:
        raise ValueError(f"{path}: no forecasts")
    if len({bool(f["warning"]) for f in forecasts}) > 1:
        raise ValueError(f"{path}: fill in warning for every forecast or for none")
    return forecasts


def known(months, cutoff):
    """Return {month: price} as it stood on the cutoff date."""
    prices = {}
    for when, versions in months.items():
        published = [price for released, price in versions if released <= cutoff]
        if published:
            prices[when] = published[-1]
    return prices


def match(forecasts, prices, jump):
    """Add the guesses and the outcome to each forecast."""
    for f in forecasts:
        if f["product"] not in prices:
            raise ValueError(f"No prices for {f['product']!r}")
        months = prices[f["product"]]
        past = known(months, f["made"])
        if f["month"] in past:
            raise ValueError(
                f"{f['product']} for {f['month']}: the price was already out on {f['made']}"
            )
        before = max((when for when in past if when < f["month"]), default=None)
        f["today_month"] = before
        f["today"] = past.get(before)
        f["year_ago"] = past.get(f"{int(f['month'][:4]) - 1:04}{f['month'][4:]}")
        # The first published figure is the outcome, so a revision cannot change a score.
        f["actual"] = months[f["month"]][0][1] if f["month"] in months else None
        f["jump"] = f["warned"] = None
        if f["today"]:
            limit = f["today"] * (100 + jump) / 100
            f["warned"] = f["warning"] == "yes" if f["warning"] else f["forecast"] >= limit
            if f["actual"]:
                f["jump"] = f["actual"] >= limit
    return forecasts


def miss(guess, actual):
    return 100 * abs(guess - actual) / actual


def mean(values):
    return sum(values) / len(values)


def errors(rows, guess):
    """Average miss of the forecast and of one guess over the same rows."""
    rows = [r for r in rows if r["actual"] and r[guess]]
    if not rows:
        return None
    return (
        len(rows),
        mean([miss(r["forecast"], r["actual"]) for r in rows]),
        mean([miss(r[guess], r["actual"]) for r in rows]),
    )


def totals(rows, basket):
    """Add up the basket for each month that has every item from one forecast date."""
    groups = defaultdict(dict)
    for r in rows:
        if r["product"] in basket:
            groups[r["made"], r["month"]][r["product"]] = r
    output = []
    for items in groups.values():
        if len(items) == len(basket):
            output.append(
                {
                    name: sum(items[p][name] * basket[p] for p in basket)
                    if all(items[p][name] for p in basket)
                    else None
                    for name in ("forecast", "actual", *GUESSES)
                }
            )
    return output


def episodes(rows):
    """Group jumps of one product in consecutive target months."""
    groups = []
    for r in sorted((r for r in rows if r["jump"]), key=lambda r: (r["product"], r["month"])):
        index = int(r["month"][:4]) * 12 + int(r["month"][5:])
        if groups and groups[-1][-1][0] == (r["product"], index - 1):
            groups[-1].append(((r["product"], index), r))
        else:
            groups.append([((r["product"], index), r)])
    return [[r for _, r in group] for group in groups]


def share(part, whole):
    return f"{100 * part / whole:.0f}%" if whole else "n/a"


def report(rows, jump, basket=None):
    scored = [r for r in rows if r["actual"]]
    lines = [f"Forecasts: {len(rows)}. With a published price: {len(scored)}."]
    products = sorted({r["product"] for r in rows})
    for guess, title in GUESSES.items():
        table = [(p, errors([r for r in rows if r["product"] == p], guess)) for p in products]
        table.append(("All forecasts", errors(rows, guess)))
        if basket:
            table.append(("Basket total", errors(totals(rows, basket), guess)))
        lines += ["", f"| Average miss | Scored | Forecast | {title} |", "| --- | --- | --- | --- |"]
        for name, result in table:
            cells = (
                [str(result[0]), f"{result[1]:.2f}%", f"{result[2]:.2f}%"]
                if result
                else ["0", "n/a", "n/a"]
            )
            lines.append(f"| {name} | {' | '.join(cells)} |")
    judged = [r for r in scored if r["jump"] is not None]
    warned = sum(r["warned"] for r in judged)
    jumps = sum(r["jump"] for r in judged)
    caught = sum(r["warned"] and r["jump"] for r in judged)
    groups = episodes(judged)
    lines += [
        "",
        f"| Rises of at least {jump.normalize():f}% | Result |",
        "| --- | --- |",
        f"| Jumps caught | {caught} of {jumps} ({share(caught, jumps)}) |",
        f"| Jumps missed | {jumps - caught} |",
        f"| Warnings that were right | {caught} of {warned} ({share(caught, warned)}) |",
        f"| False alarms | {warned - caught} |",
        f"| Forecasts followed by a jump, warned or not | {jumps} of {len(judged)}"
        f" ({share(jumps, len(judged))}) |",
        f"| Separate episodes with a warning | {sum(any(r['warned'] for r in g) for g in groups)}"
        f" of {len(groups)} |",
    ]
    return "\n".join(lines)


def write_outcomes(path, rows):
    names = ["made", "month", "product", "forecast", "today_month", "today", "year_ago"]
    names += ["actual", "warned", "jump"]
    text = {None: "", True: "yes", False: "no"}
    with open(path, "w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(names)
        for r in rows:
            values = (r[name] for name in names)
            writer.writerow([text[v] if v is None or isinstance(v, bool) else v for v in values])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("prices", help="CSV with product, month, published and price")
    parser.add_argument("forecasts", help="CSV with made, month, product and price")
    parser.add_argument("--basket", help="CSV with product and quantity")
    parser.add_argument("--jump", default="10", help="rise in percent that counts as a jump")
    parser.add_argument("--outcomes", help="save every forecast and its result to this CSV")
    args = parser.parse_args(argv)
    try:
        jump = number(args.jump, "--jump")
        rows = match(read_forecasts(args.forecasts), read_prices(args.prices), jump)
        basket = {}
        if args.basket:
            for where, row in read(args.basket, ["product", "quantity"]):
                if row["product"] in basket:
                    raise ValueError(f"{where}: {row['product']} appears twice")
                basket[row["product"]] = number(row["quantity"], where)
            unknown = sorted(set(basket) - {r["product"] for r in rows})
            if unknown or not basket:
                raise ValueError(f"{args.basket}: no forecast for {', '.join(unknown) or 'any item'}")
        if args.outcomes:
            write_outcomes(args.outcomes, rows)
        sys.stdout.reconfigure(encoding="utf-8")
        print(report(rows, jump, basket))
    except (OSError, ValueError) as error:
        sys.exit(f"error: {error}")


if __name__ == "__main__":
    main()
