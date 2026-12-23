# duration-convexity-lab

Compare finite-difference bond duration and convexity against exact repricing.

Verify whether a risk approximation matches an exact cash-flow repricing under a parallel continuous-yield shock. Given explicit times and amounts, compute `P(y)=sum(CF*exp(-y*t))`, central-difference duration `(P(y-h)-P(y+h))/(2*h*P(y))`, and convexity `(P(y-h)+P(y+h)-2*P(y))/(h²*P(y))`. Scenario comparisons use percentage return as a decimal. No changing flows, options, curve shape or credit spread dynamics; shocks need not be small for exact repricing, but quadratic approximations can diverge.

## Offline interactive stress lab

**Inspect the curve, not just a duration number.** [Download the synthetic example report](example-report.html) (GitHub may show the HTML source; save the raw file and open it in a local browser). Or create a new standalone report from your own JSON:

```sh
python report.py example.json --output shock-report.html --range-bp 300
```

Open `shock-report.html` locally. It contains the price–yield curve, a shared-axis comparison of exact, duration-only and quadratic returns, the supplied scenario and cash-flow tables, and a 1-bp keyboard-friendly shock slider. The selected shock displays its exact price, return and the signed error of each approximation. Every slider value comes from an exact Python calculation, not a browser-only approximation. The range is 10–2,000 bp in either direction (default ±300 bp); scenarios supplied beyond it stay in the separate table. The plots and tables remain usable with JavaScript disabled. No web requests, CDNs, plugins, third-party libraries or hosted server are required. A report contains the actual cash-flow input, so review it before sharing with anyone.

### Independent check

For a single synthetic 100-unit payment at year 5 with continuous yield zero, the base price is exactly 100. At +100 bp, `100 × exp(-0.01 × 5) = 95.1229424500714`; exact return is about −4.87705755%, first-order return −5%, second-order return −4.875%, and the quadratic approximation misses by about +0.205755 basis points of return. The test suite independently checks these figures, the chart bounds, integer grid, offline HTML, unchanged legacy CLI, invalid ranges and negative yields.

The original JSON CLI and `run(data)` API remain available below.

## Run

Python 3.10+; no dependencies or network access. Amounts are synthetic.

```sh
python duration_convexity_lab.py example.json
python -m unittest discover -v
```

The CLI also accepts `-` instead of a filename for stdin. It emits JSON to stdout; invalid input returns exit code 2 with a diagnostic on stderr.

### Example input

```json
{
  "cashflows": [
    {
      "years": 1,
      "amount": 5
    },
    {
      "years": 2,
      "amount": 5
    },
    {
      "years": 3,
      "amount": 105
    }
  ],
  "continuous_yield": 0.05,
  "bump_bp": 1,
  "scenario_bp": [
    -50,
    50,
    200
  ]
}
```

### Example output

```json
{
  "base_price": 99.65467173731444,
  "effective_duration_years": 2.8591488290979727,
  "effective_convexity_years_squared": 8.391196548873522,
  "scenarios": [
    {
      "shock_bp": -50,
      "exact_return": 0.014401154511188174,
      "duration_only_return": 0.014295744145489864,
      "duration_convexity_return": 0.014400634102350783,
      "approx_error": -5.204088373914062e-07
    },
    {
      "shock_bp": 50,
      "exact_return": -0.014191370732333342,
      "duration_only_return": -0.014295744145489864,
      "duration_convexity_return": -0.014190854188628945,
      "approx_error": 5.165437043964938e-07
    },
    {
      "shock_bp": 200,
      "exact_return": -0.0555374428256602,
      "duration_only_return": -0.057182976581959456,
      "duration_convexity_return": -0.05550473727218475,
      "approx_error": 3.270555347544696e-05
    }
  ]
}
```

### Library use

```python
import json
from duration_convexity_lab import run
with open("example.json", encoding="utf-8") as f:
    result = run(json.load(f))
```

## Background reading

[FINRA: Duration and interest-rate risk](https://syndication.finra.org/content/duration-what-interest-rate-hike-could-do-your-bond-portfolio).

## Scope

This tool verifies a simplified, explicit reproducible model. It is not a pricing feed, accounting system, security master, official exchange convention engine or investment recommendation. Validate the actual instrument terms, market conventions and currency before production use. MIT licensed.
