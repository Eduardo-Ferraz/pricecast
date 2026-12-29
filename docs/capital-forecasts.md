# Forecast a basket in a Brazilian capital

[`tools/forecast_capitals.py`](../tools/forecast_capitals.py) turns the copies saved by [`conab_prices.py`](conab-prices.md) into a dated forecast for any of the 27 state capitals. It needs Python 3.11 or later and no packages.

```sh
python tools/conab_prices.py fetch
python tools/forecast_capitals.py ES > forecasts/vitoria-2027-02.csv
python tools/forecast_capitals.py ES --test
```

The first command saves the prices. The second writes a file that [`score_forecasts.py`](score-forecasts.md) can read. The third shows how the same rule would have done in the past, in your city and in the others.

The default products are rice, black beans, crystal sugar, coffee, soybean oil and long-life milk. Conab does not follow all of them in every capital, so the ones without a price are skipped with a message. To choose others, add their IDs after the state code. Options: `--ahead` sets how many months after the latest price (3 if omitted) and `--jump` sets the rise that counts as a warning (10% if omitted).

## The rule

> Next price = latest price in the city × the median one-month change of that product across the capitals.

A product needs prices in at least four capitals in both months. Only prices from September 2025 on are used, because [the source changes there](conab-prices.md#do-not-compare-across-september-2025). When Conab revises a price, the first published one stays. When it lists two prices for a month, that month is left out.

## Does it beat an unchanged price?

A little, on average, and not for every food. These are past forecasts three months ahead, with prices from September 2025 to November 2026. Lower is better.

| Product | Vitória, this rule | Vitória, unchanged | Others, this rule | Others, unchanged |
| --- | --- | --- | --- | --- |
| Rice | 9.84% | 10.08% | 6.07% | 6.78% |
| Black beans | 7.99% | 9.47% | 7.32% | 9.62% |
| Crystal sugar | 5.02% | 6.21% | 4.26% | 5.09% |
| Coffee | 6.08% | 7.72% | 3.95% | 5.30% |
| Soybean oil | 4.82% | 4.82% | 5.04% | 4.78% |
| Long-life milk | 11.21% | 8.60% | 7.68% | 6.91% |
| Average of the products | 7.49% | 7.81% | 5.72% | 6.41% |
| Average of the forecasts | 7.49% | 7.81% | 5.51% | 5.92% |

Vitória has 66 forecasts and the other capitals have 1,417. Black beans have prices in only five capitals, so they are 44 of those 1,417 and still a sixth of the average of the products. The last row gives each forecast the same weight.

The price of the same month last year is a much worse guess. It exists only for September to November 2026. In those months, over all forecasts:

| | Forecasts | This rule | Unchanged | Same month last year |
| --- | --- | --- | --- | --- |
| Vitória | 18 | 8.00% | 7.97% | 16.52% |
| Other capitals | 384 | 5.52% | 5.63% | 12.28% |

- **The rule was picked by its results in the other 26 capitals.** It was one of 14 simple variants compared there: unchanged price, the city's own change, the common change, a pull toward the median price, and mixes of them. A common change multiplied by 1.5 did as well as this one, and the simpler version was kept. The Vitória results were printed in the same run, so this was not a blind test. The forecast on record below is.
- **The test uses revised prices.** Prices from December 2025 on all come from the file of 27 December 2026. A forecast made at the time would have used the prices published then, and Conab may have changed some of them since.
- **The gain in Vitória is too small to count on.** Each product has 11 forecasts that overlap, so there are far fewer than 66 independent results.
- **It is worse for milk.** Milk rose and fell again within a few months, and the rule kept following the last move.
- **It does not see price jumps coming.** In Vitória, 15 of the 66 forecasts were followed by a rise of at least 10%. The rule warned about none of them.

## The forecast on record

[forecasts/vitoria-2027-02.csv](../forecasts/vitoria-2027-02.csv) was made on 29 December 2026 (UTC) for February 2027, from the file Conab published on 27 December 2026. Prices are in Brazilian reais, in the units Conab uses.

| Product | February 2027 | Warning |
| --- | --- | --- |
| Rice | 4.44 | no |
| Black beans | 8.29 | no |
| Crystal sugar | 3.21 | no |
| Coffee | 41.95 | no |
| Soybean oil | 9.34 | no |
| Long-life milk | 5.22 | no |

Do not edit that file. When Conab publishes February 2027, fetch it and score all six products:

```sh
python tools/conab_prices.py fetch
python tools/conab_prices.py series ES 4693 8781 4218 4704 11871 4998 > prices/vitoria.csv
python tools/score_forecasts.py prices/vitoria.csv forecasts/vitoria-2027-02.csv
```

If the average miss is larger than the one for an unchanged price, the rule did not help in Vitória.

Source of the prices: [Conab](https://portaldeinformacoes.conab.gov.br/). The prices themselves are not included, for the reason given in [the price page](conab-prices.md#terms).
