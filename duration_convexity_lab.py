"""Compare finite-difference bond duration and convexity against exact repricing."""
import argparse
import json
import sys
from pathlib import Path
import math


def number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise ValueError(f"{name} must be numeric")
    try:
        result = float(value)
    except (ValueError, OverflowError):
        raise ValueError(f"{name} must be numeric") from None
    if not math.isfinite(result):
        raise ValueError(f"{name} must be finite")
    return result

def pv(cashflows, y):
    return math.fsum(amount*math.exp(-y*time) for time,amount in cashflows)


def run(data):
    y=number(data['continuous_yield'],'continuous_yield')
    bump=number(data.get('bump_bp',1),'bump_bp')/10000
    if not (1e-7 <= bump <= .05): raise ValueError('bump must be from .001 to 500 basis points')
    raw=data['cashflows']
    if not isinstance(raw,list) or not raw: raise ValueError('cashflows must be nonempty array')
    cashflows=[]
    for x in raw:
        t=number(x['years'],'years'); a=number(x['amount'],'amount')
        if t<=0 or a<0: raise ValueError('positive time and nonnegative amount required')
        cashflows.append((t,a))
    p=pv(cashflows,y)
    if not math.isfinite(p) or p<=0: raise ValueError('positive finite price required')
    minus,plus=pv(cashflows,y-bump),pv(cashflows,y+bump)
    duration=(minus-plus)/(2*p*bump)
    convexity=(minus+plus-2*p)/(p*bump*bump)
    scenarios=[]
    for bp in data.get('scenario_bp',[-100,100]):
        dy=number(bp,'scenario_bp')/10000
        exact=pv(cashflows,y+dy)/p-1
        approx=-duration*dy+0.5*convexity*dy*dy
        scenarios.append({'shock_bp':bp,'exact_return':exact,'duration_only_return':-duration*dy,'duration_convexity_return':approx,'approx_error':approx-exact})
    return {'base_price':p,'effective_duration_years':duration,'effective_convexity_years_squared':convexity,'scenarios':scenarios}

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', help='JSON file, or - for stdin')
    args = parser.parse_args(argv)
    try:
        raw = sys.stdin.read() if args.input == '-' else Path(args.input).read_text(encoding='utf-8')
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError('input must be a JSON object')
        print(json.dumps(run(data), indent=2, allow_nan=False))
    except (ValueError, TypeError, KeyError, ArithmeticError, OSError) as error:
        print(f'error: {error}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
