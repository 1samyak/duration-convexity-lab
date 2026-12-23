# Duration & convexity lab

Duration is a useful sensitivity estimate, not an exact price change. Compare a rate shock against actual cash-flow repricing, then check whether adding convexity closes the gap. This lab includes an offline visual report for doing that without uploading a portfolio.

## Try it

Python 3.10+; standard library only. From the repository root:

```sh
python duration_convexity_lab.py example.json
```

The bundled cash flows of 5, 5 and 105 are discounted at 5% continuous annual yield. Base price is about **99.6547**; duration **2.8591 years**; convexity **8.3912 years²**. At +200 bp:

| Method | Return vs base |
|---|---:|
| Exact repricing | -5.553744% |
| Duration only | -5.718298% |
| Duration + convexity | -5.550474% |

The quadratic result is approximately 0.3271 basis points of return above the exact result. JSON returns are decimal fractions, not display percentages.

## Visual stress test

[Save the example HTML report](example-report.html) from the raw file and open it in a local browser, or generate one using:

```sh
python report.py example.json --output shock-report.html --range-bp 300
```

The standalone report has two SVG charts (price–yield and exact versus approximate return), a keyboard-accessible 1-bp shock slider, common scales, live approximation errors and the original scenario and cash-flow tables. Python precomputes each integer-bp shock; the browser only selects a precomputed result. Charts and tables still work without JavaScript. Use `--range-bp` from 10 to 2,000 for a symmetric range; input scenarios outside the chart remain in their table. No web server, dependencies, external assets or data transmission. The HTML contains your inputs, so review it before sharing.

**Independent check:** a synthetic 100-unit payment due in five years at base yield 0 gives a 100 base price. At +100 bp, `100 × exp(-0.01 × 5)` equals 95.1229424500714. The exact return is -4.87705755%; the linear and quadratic approximations are about -5% and -4.875%. The second-order error is about +0.205755 bp of return; tests compare these figures independently.

## Conventions and limits

Exact price: `P(y) = Σ CF × exp(-y × t)`. With central bump `h`, duration is `(P(y-h)-P(y+h))/(2hP(y))` and convexity is `(P(y-h)+P(y+h)-2P(y))/(h²P(y))`. The first-order return is `-D × Δy`; the second-order return adds `0.5 × C × Δy²`. The model assumes fixed nonnegative cash flows, flat continuous discounting and parallel yield shocks. It does not model embedded options, credit spread changes, curve-shape movements or trading costs. This is a reproducible scenario model, not investment advice.

Background: [FINRA on duration and interest-rate risk](https://syndication.finra.org/content/duration-what-interest-rate-hike-could-do-your-bond-portfolio).

## Develop

The script accepts a JSON filename or `-` for stdin and writes JSON to stdout. Its `run(data)` function accepts a loaded JSON object. Invalid CLI input exits with code 2.

```sh
python -m unittest discover -v
```

MIT license.
