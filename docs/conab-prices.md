# Monthly food prices for 27 Brazilian capitals

[`tools/conab_prices.py`](../tools/conab_prices.py) builds a monthly retail price series from the files published by [Conab](https://portaldeinformacoes.conab.gov.br/), Brazil's national supply company. It needs Python 3.11 or later and no packages.

```sh
python tools/conab_prices.py fetch
python tools/conab_prices.py products SP
python tools/conab_prices.py series SP > prices/sao-paulo.csv
```

The default products are rice, coffee, refined sugar, soybean oil and beef topside. To choose others, add their IDs from the `products` list after the state code. Not every product is surveyed in every capital: many capitals have crystal sugar (`4218`) instead of refined (`4222`).

## Save a copy every month

Conab's file holds only the latest 12 months. Without older copies, you cannot compare a price with the same month last year. Run `fetch` each month to keep them.

The Internet Archive has a copy from 30 December 2025. With it, the series starts in December 2024:

```sh
python tools/conab_prices.py fetch "https://web.archive.org/web/20251230201950id_/https://portaldeinformacoes.conab.gov.br/downloads/arquivos/PrecosMensalMunicipio.txt"
```

## Do not compare across September 2025

Conab's retail prices appear to change source in September 2025. We found no notice from Conab. In São Paulo, rice, coffee, sugar and soybean oil differ from the [DIEESE](https://www.dieese.org.br/cesta/) averages in every month from December 2024 to August 2025. From September 2025 to November 2026 they match within one cent.

The switch looks like a price rise. Across the capitals, leaving bananas out, 37% of the 175 prices available in both months moved by at least 10%. The month before, it was 5% of 439. A forecast that crosses this month would mix that switch with real price changes. The tool marks it as `series break`. Start at September 2025 or later when you score a forecast.

## Columns

| Column | Meaning |
| --- | --- |
| `product_id`, `product`, `city` | As Conab lists them |
| `unit` | Conab labels every price as per kilogram. See the limits below |
| `currency` | Brazilian real, not adjusted for inflation |
| `month` | Month the price refers to |
| `published` | UTC date of the first saved copy with this price. The price may have been public earlier |
| `price` | Blank when there is no usable price |
| `note` | Reason for a blank price, a revision or the series break |

To repeat a past forecast, use only the rows with `published` on or before your cutoff. Prices from the archived copy all count as published on 30 December 2025, so they cannot support an earlier cutoff. A revised price gets a new row and the first one stays.

## Limits

- **Units.** The kilogram label is not always right. The soybean oil price equals DIEESE's bottle price divided by 0.9, which fits a price per liter and a 900 ml bottle. Eggs cost less than R$ 1, which fits a price per egg.
- **Two prices for one month.** Conab lists two different banana prices for the same city and month in most cases. The tool leaves the price blank and shows both in `note`. In other months only the smaller price is listed, which looks like a different unit. Avoid bananas for now.
- **Sudden changes.** Some products jump in a way that suggests a new package or unit. Chicken breast in São Paulo went from 13.50 to 27.62 between January and February 2026. Check a large move before you call it a price rise.
- **Gaps.** Beef topside has no price from June to September 2026. Gaps are never filled.

## Terms

Conab allows full or partial reproduction for nonprofit use if you cite Conab and keep the information intact. This project's Apache 2.0 license also allows commercial use, so the data is not included here. The `prices` folder stays on your computer and Git ignores it.
