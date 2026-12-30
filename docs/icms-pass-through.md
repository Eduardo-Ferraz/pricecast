# When a state raises its sales tax, how much reaches the shelf?

## The plan, written before looking at any result

Written on 30 December 2026. The rate table was built first. The price file had been downloaded, and only its list of items, areas and months had been read.

**Question.** From 2023 to 2025, 11 of the 16 areas in Brazil's consumer price index (IPCA) saw their state raise the standard ICMS rate. Five did not. When the tax goes up, how much of it reaches packaged groceries within four months?

**Dose.** ICMS is charged inside the price. A move from rate `a` to rate `b`, passed on in full, raises the price by `ln((1 - a) / (1 - b))`. From 18% to 20% that is 2.5%. The effect is reported as a share of that number: 1 is full pass-through and 0 is none.

**Comparison.** The monthly change of one item in one area against the same item in the same month in the other areas, with one average per area. National shocks cancel out.

**Main number.** The sum of the effects in the month the tax starts and the next three, for packaged groceries, each item with the same weight. Months: January 2022 to November 2026.

**Groups, fixed now.**

- *Packaged groceries* (main): processed foods, soft drinks and cleaning products that usually pay the standard rate.
- *Basic foods*: rice, beans, flour, sugar, meat, eggs, milk, bread, coffee, oil, fruit and vegetables. Many states tax them less, so the effect should be smaller.
- *Services without ICMS* (placebo): rent, repairs, doctors, hairdressers, schools. The effect should be zero.
- Left out: fuel, electricity, telecoms, alcohol, tobacco and medicines, which have their own rates or price caps.

**Checks.** The three months before the tax starts should show nothing. Leave out one area at a time. Weight items by their share in the index. Drop monthly moves above 20%. Remove Sergipe, where the rate was 22% for 12 days before settling at 19%.

**Uncertainty.** 95% range from leaving out one area at a time (jackknife, 15 degrees of freedom). A second test hands each area's tax history to another area at random, 5,000 times, and asks how often chance does as well.

**What would change our mind.** If the range includes 0, we cannot say the tax reaches the shelf. If it includes 1, we cannot say it is less than full. If the placebo or the months before move too, the design has failed and no number should be used.

**Prediction.** Mato Grosso do Sul goes from 17% to 19% on 11 March 2027. The estimate above, whatever it is, becomes a frozen forecast for Campo Grande from March to June 2027.
