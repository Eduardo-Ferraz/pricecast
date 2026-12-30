# When Brazil cut the tax on gasoline, how much reached the pump?

## The plan, written before looking at any result

Written on 30 December 2026. The tax table ([fuel-tax-doses.csv](fuel-tax-doses.csv)) was built first. No price file had been opened. We had seen news reports that gasoline fell everywhere in July 2022, and the ministry's list of pump prices for the week before the cut.

**Question.** When a state cuts the tax on gasoline, how much of the cut reaches the driver, how fast, and does a cut pass through as fully as a rise?

**Why gasoline.** The [grocery study](https://github.com/Tokens4Humanity/pricecast/tree/main/docs) had to use each state's standard rate, because the rate each product really pays is not in one table. For gasoline the tax in reais per litre is published for every state. The unknown dose becomes a known one.

**Prices.** ANP weekly average pump price of regular gasoline, by state, 27 states. One number per state per week.

**The cut (main test).** Complementary Law 194 of 23 June 2022 capped the rate. On 1 July the price used to compute the tax also changed, from a value frozen in November 2021 to a 60-month average. States acted between 23 June and 8 July. The dose is the fall in ICMS in R$ per litre, rate part plus base part, from the energy ministry's table of 4 July 2022. It runs from R$0.61 to R$1.25. Roraima is corrected: it already charged 23%, not 25%.

- Before: the two weeks from 12 to 25 June 2022. After: the four weeks from 31 July to 27 August 2022.
- Estimate: across the 27 states, the slope of the price change on the tax change. 1 is full pass-through, 0 is none.
- What every state shares (the federal tax cut of R$0.69 on the same date, refinery prices, oil) goes into the intercept and does not count.

**The rises.**

- *June 2023 (main rise).* On 1 June 2023 every state moved to R$1.22 per litre. The dose is 1.22 minus the state's tax in the second half of May 2023 (Fecombustíveis). It runs from -R$0.12 to +R$0.30. Before: 14 to 27 May. After: 2 to 29 July 2023, the same distance from the change as in the cut.
- *March and April 2023.* Twelve states raised the standard rate between 8 March and 1 April, and gasoline paid it. The dose is the rate rise times the tax base of 1 March. Before: 12 to 25 February. After: 30 April to 27 May 2023. These are the same tax rises as in the grocery study, so this is its missing positive control: a product known to pay the full rise.
- *National rises* (February 2024, February 2025, January 2026). All states move together, so there is no comparison group. We only describe them.

**Placebos.**

1. *Diesel S10 on the gasoline dose*, with diesel's own tax change held fixed. It should not move with the gasoline tax. This applies to the cut and to June 2023.
2. *False dates.* Between November 2021 and June 2022 the tax was frozen. The same calculation on every window that ends before the law should give slopes around zero.
3. Hydrous ethanol and natural gas are not clean placebos. Ethanol is a substitute and its own tax was cut in the same weeks. Natural gas is sold in few states. We report ethanol with its own tax held fixed, as a spillover and not as a test.

**Speed.** The slope for each week from 12 weeks before to 16 weeks after. We report the first week that reaches half, and 90%, of the main estimate.

**Uncertainty.** One observation per state, so 27 clusters. 95% range from leaving out one state at a time (jackknife, t with 25 degrees of freedom). Second test: shuffle the doses between states 10,000 times. For cut against rise, the difference is computed leaving out the same state in both.

**What we could detect.** If state prices drift apart by about R$0.10 in these weeks, the standard error is about 0.11 for the cut, 0.16 for June 2023 and 0.33 for March and April. So the cut can tell full from 70%. The June rise can tell full from half. The spring rises can only tell full from nothing. We will measure the drift on the frozen weeks and report it.

**Checks.** Leave one state out. Leave out Bahia and Amazonas, whose refineries are private. Weight by stations surveyed. Use only the rate part as the dose, since the states chose neither part of it but the law set the cap. Recount with state capitals only, from ANP's city file. For June 2023, hold the May price level fixed, because the old tax partly followed local prices.

**What would change our mind.**

- If the diesel range excludes zero, or false dates often give slopes as large as the estimate, the design has failed and the number is a lead only.
- If the range for the cut includes 1, we cannot say that anyone kept part of the cut.
- We claim that cuts and rises differ only if the range of the difference excludes zero.
