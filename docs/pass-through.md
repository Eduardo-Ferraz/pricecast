# Does a cheaper tomato at the wholesale market reach the shopper?

In [the cost of living discussion](https://github.com/orgs/Tokens4Humanity/discussions/7), a question came up: if fewer tomatoes spoil on the way to the supermarket, do tomatoes get cheaper, or does the supermarket keep the difference?

We have no data on losses by shipment. This page measures the last step instead: when the price falls at the Ceasa, the wholesale market of a Brazilian city, how much of the fall shows up in the shops of the same city?

**Most of it, and soon.** When tomatoes get 10% cheaper at the Ceasa, they get about 7% cheaper in the shops within four months, counting the month of the fall. Most of that comes in the same month and the next. In money, a fall of R$1.00 per kilo at the Ceasa goes with a fall of about R$1.31 in the shop (95% range: 1.02 to 1.48). We found no sign that shops pass on rises and hold back falls.

## Run it

```sh
python tools/conab_prices.py fetch
python tools/conab_prices.py fetch "https://web.archive.org/web/20251230201950id_/https://portaldeinformacoes.conab.gov.br/downloads/arquivos/PrecosMensalMunicipio.txt"
python tools/pass_through.py fetch
python tools/pass_through.py report
python tools/pass_through.py check
```

It needs Python 3.11 or later and no packages. The first two commands save shop prices per kilo, which only the R$ table uses. Conab replaces its file every month, so that table can change a little with a later copy. We used the one published on 27 December 2026. Without it, onions, carrots and apples have no price per kilo, and potatoes have 8 cities instead of 11. The third saves about 24 MB from the Internet Archive, which can take ten minutes.

## Results

The data runs from January 2022 to the end of 2025. It covers the 11 cities that have both a Ceasa in this file and a price index of their own, from Porto Alegre in the south to Rio Branco in the Amazon. The full list is at the top of [the tool](../tools/pass_through.py). Porto Alegre has only 2022, and Brasília stops at the end of 2024.

| Ceasa price moves 1% | Regions | Rows | Same month | Next month | Four months | 95% range |
| --- | --- | --- | --- | --- | --- | --- |
| Tomato | 11 | 415 | 0.45 | 0.20 | 0.69 | 0.58 to 0.75 |
| Potato | 11 | 410 | 0.41 | 0.21 | 0.61 | 0.43 to 0.75 |
| Onion | 11 | 428 | 0.41 | 0.24 | 0.70 | 0.61 to 0.82 |
| Carrot | 10 | 384 | 0.44 | 0.17 | 0.62 | 0.51 to 0.68 |
| Apple | 11 | 400 | 0.23 | 0.12 | 0.42 | 0.22 to 0.57 |
| Banana, nanica | 6 | 212 | 0.32 | 0.06 | 0.45 | 0.33 to 0.55 |
| Banana, prata | 11 | 428 | 0.12 | 0.09 | 0.22 | 0.13 to 0.31 |
| Papaya | 11 | 428 | 0.29 | 0.15 | 0.45 | 0.33 to 0.52 |
| Watermelon | 6 | 240 | 0.17 | 0.08 | 0.18 | -0.06 to 0.39 |
| Lettuce | 11 | 388 | 0.10 | 0.05 | 0.21 | 0.16 to 0.27 |
| Cabbage | 4 | 137 | 0.18 | 0.16 | 0.39 | 0.30 to 0.52 |

Read the first row like this: when tomatoes move 1% at the Ceasa, shop prices move 0.45% in the same month, 0.20% in the next, and 0.69% in total by the fourth.

A shop that passes on the whole change **in money** still shows less than 1% here, because the Ceasa price is only part of what you pay. The next table compares money with money, for the five products that Conab prices by the kilo in shops.

| Ceasa price moves R$1 | Regions | Ceasa share of shop price | Four months, R$ | 95% range |
| --- | --- | --- | --- | --- |
| Tomato | 11 | 55% | 1.31 | 1.02 to 1.48 |
| Potato | 11 | 58% | 0.90 | 0.52 to 1.22 |
| Onion | 11 | 74% | 0.99 | 0.90 to 1.10 |
| Carrot | 10 | 61% | 1.06 | 0.89 to 1.15 |
| Apple | 6 | 60% | 0.91 | 0.45 to 1.19 |

A value of 1.00 means that the whole change reached the shopper. Onions and carrots are close to it with a narrow range. Potatoes and apples are too, but with ranges too wide to say more. Tomatoes moved more than the Ceasa price did. Two possible reasons: a shop buys more than one kilo for each kilo it sells, because some is lost, or the Ceasa average is pulled down by cheap grades that shops rarely sell. We tested neither, so read 1.31 as "at least most of it", not as shops cutting more than they save.

Do shops pass on rises faster than falls? The difference is clear for one product of 11, apples, and it goes the other way. With 11 products, one such result can be chance.

| Four months, % | Rise | Fall | Fall minus rise | 95% range |
| --- | --- | --- | --- | --- |
| Tomato | 0.61 | 0.74 | +0.13 | -0.18 to +0.40 |
| Potato | 0.75 | 0.43 | -0.32 | -0.63 to +0.02 |
| Onion | 0.65 | 0.71 | +0.06 | -0.22 to +0.41 |
| Carrot | 0.55 | 0.63 | +0.08 | -0.23 to +0.41 |
| Apple | 0.21 | 0.58 | +0.37 | +0.04 to +0.67 |
| Banana, nanica | 0.52 | 0.39 | -0.13 | -0.50 to +0.16 |
| Banana, prata | 0.32 | 0.16 | -0.15 | -0.31 to +0.06 |
| Papaya | 0.47 | 0.41 | -0.06 | -0.35 to +0.24 |
| Watermelon | 0.23 | 0.18 | -0.05 | -0.19 to +0.06 |
| Lettuce | 0.23 | 0.20 | -0.03 | -0.14 to +0.06 |
| Cabbage | 0.44 | 0.37 | -0.07 | -0.48 to +0.36 |

## What this does not show

- **It is not a test of waste.** It follows the ups and downs of the Ceasa price, whatever caused them. A lasting saving could behave differently, and a loss avoided inside the shop never passes through the Ceasa.
- **The evidence is mostly national.** Prices in the 11 cities rise and fall together, so 415 rows are far fewer than 415 independent tests. The ranges take this into account by drawing whole quarters. When we keep only what is particular to each city, the tomato effect stays at 0.52, while potatoes drop to 0.14 and carrots to 0.06.
- **Two products fail a check.** The Ceasa price of the next two months cannot move today's shop price, so its effect should be zero. It is 0.15 for prata bananas and 0.10 for watermelons. Do not rely on those two.
- **The products are not identical.** The Ceasa price mixes grades and sizes, and the shop price is an average of supermarkets, street markets and small shops. This matters most for the R$ table.

| Four months, % | All | Next two months, should be 0 | Leaving one region out | Only what is particular to the city |
| --- | --- | --- | --- | --- |
| Tomato | 0.69 | +0.04 | 0.66 to 0.74 | 0.52 |
| Potato | 0.61 | -0.01 | 0.59 to 0.66 | 0.14 |
| Onion | 0.70 | -0.03 | 0.68 to 0.72 | 0.36 |
| Carrot | 0.62 | +0.02 | 0.59 to 0.64 | 0.06 |
| Apple | 0.42 | -0.01 | 0.38 to 0.49 | 0.11 |
| Banana, nanica | 0.45 | +0.02 | 0.35 to 0.53 | 0.24 |
| Banana, prata | 0.22 | +0.15 | 0.18 to 0.37 | 0.17 |
| Papaya | 0.45 | -0.01 | 0.42 to 0.52 | 0.31 |
| Watermelon | 0.18 | +0.10 | 0.10 to 0.32 | 0.14 |
| Lettuce | 0.21 | +0.02 | 0.19 to 0.23 | 0.21 |
| Cabbage | 0.39 | +0.00 | 0.30 to 0.46 | too few regions |

## The rule

1. **Ceasa change:** reais divided by kilos, month against month, for each variety sold in both months, weighted by kilos. A cheaper mix of varieties does not count as a price fall.
2. **Shop change:** the monthly change of the same product in the consumer price index of the same region.
3. **Effect:** least squares of the shop change on the Ceasa change of the same month and the three before, with one average per region. The total is the sum of the four.
4. **Range:** 1,000 new samples of whole quarters, all cities together.
5. **R$ table:** the first shop price per kilo from September 2025 on, carried back with the price index. Older prices are not used, because [the source changes there](conab-prices.md#do-not-compare-across-september-2025).

Months with less than 1,000 kg at a Ceasa are left out (185), and so are jumps of more than five times in one variety (22). We looked at them: they are records such as apples at R$90 a kilo or onions at R$0.

The percent tables follow a rule written before we saw any result. The R$ table and the checks were added after.

## Sources

- **Ceasa:** monthly file of [Prohort](https://portaldeinformacoes.conab.gov.br/), by Conab. The tool uses the [Internet Archive copy of 7 January 2026](https://web.archive.org/web/20260107032255/https://portaldeinformacoes.conab.gov.br/downloads/arquivos/ProhortMensal.txt), so that anyone gets the same numbers.
- **Shops:** [IPCA, table 7060](https://sidra.ibge.gov.br/tabela/7060), by IBGE, and [Conab prices per kilo](conab-prices.md).

The prices themselves are not included, for the reason given in [the price page](conab-prices.md#terms).
