# 115 · Shelves were empty on most days after the forecast model with the "lowest error" went live

## Problem
A food retailer compared two sales forecasts for a product. The table used the average
percentage error (MAPE), and the lower value won:

| Forecast for every day | Average percentage error | Units forecast compared with real sales |
|---|---|---|
| 75 units | **65%** | 22.7% too few |
| 100 units | 81% | 3.1% too many |

The store really sells 97 units a day on average. The retailer took the 75-unit model
because of its lower error. In the test year, sales were higher than its forecast on 241 of
365 days. On those days customers found an empty shelf.

## Root cause
The percentage error divides each mistake by **that day's sales**. This is not fair to both
sides:

- A forecast that is too low can be wrong by at most 100% (forecast 0).
- A forecast that is too high has no upper limit. Forecast 100 on a day with 10 sales is an
  error of 900%.

Quiet days therefore dominate the average, and a model looks better if it always guesses
low. The measure also skips days without sales, as it cannot divide by zero.

## Solution
`choose_model` uses two other measures:

1. **Bias:** forecast total compared with the sales total. A model that is more than 10% too
   low or too high is dropped. This removes the 75-unit model.
2. **WAPE:** the sum of all errors divided by the sum of all sales. One wrong unit counts the
   same on every day, and days without sales count too. Here the 100-unit model has 38.5%
   and the 75-unit model 42.0%.

The bias check is needed as well. With a few very good sales days, WAPE alone can still
prefer a slightly low forecast.

## Trade-offs
- The 10% limit is a choice. For fresh food it may be right to forecast a bit low on
  purpose, for spare parts a bit high. Then forecast the sales level you want to cover
  ("enough on 9 of 10 days") and measure that directly.
- WAPE is dominated by products that sell a lot. Look at slow sellers separately.
- The bias is a total. Too many on Monday and too few on Saturday can cancel out, so also
  check it per weekday and per store.
- If the model is **trained** to minimise percentage error, it learns to guess low. Change
  the training goal too, not only the comparison.

## Run
```bash
python -m unittest -v test_solution.py
```
