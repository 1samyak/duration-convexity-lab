"""Create a portable, offline yield-shock report for duration-convexity-lab."""
import argparse
import html
import json
import math
import sys
from pathlib import Path
from duration_convexity_lab import number, pv, run

# Fixed plot geometry makes paths reproducible and the slider keyboard accessible.
LEFT, RIGHT, TOP, BOTTOM = 82, 680, 18, 228
COLORS = {'exact': '#145b82', 'duration': '#96601c', 'quadratic': '#673ab7'}


def finite(value):
    if not math.isfinite(value):
        raise ValueError('nonfinite plot result; choose a smaller stress range')
    return value


def point(cashflows, annual_yield, base, duration, convexity, bp):
    """Numeric chart point; exact price must remain strictly positive."""
    dy = bp / 10000
    price = finite(pv(cashflows, annual_yield + dy))
    if price <= 0:
        raise ValueError('scenario price underflow; choose smaller shocks')
    exact = finite(price / base - 1)
    linear = finite(-duration * dy)
    quadratic = finite(linear + .5 * convexity * dy * dy)
    return dict(bp=bp, price=price, exact=exact, duration=linear,
                quadratic=quadratic, error_bp=finite((quadratic - exact) * 10000))


def report_data(data, range_bp=300):
    """Build all chart data without changing the regular JSON CLI contract."""
    if isinstance(range_bp, bool) or not isinstance(range_bp, int) or not 10 <= range_bp <= 2000:
        raise ValueError('chart range must be an integer from 10 to 2000 bp')
    result = run(data)
    cashflows = [(number(row['years'], 'years'), number(row['amount'], 'amount'))
                 for row in data['cashflows']]
    y = number(data['continuous_yield'], 'continuous_yield')
    base = finite(result['base_price'])
    d = finite(result['effective_duration_years'])
    c = finite(result['effective_convexity_years_squared'])
    # Compute all 1 bp increments once. JS selects an already verified Python result;
    # no duplicate financial formulas or client-side rounding discrepancies.
    points = [point(cashflows, y, base, d, c, bp) for bp in range(-range_bp, range_bp+1)]
    for row in result['scenarios']:
        finite(row['exact_return']); finite(row['duration_only_return']); finite(row['duration_convexity_return']); finite(row['approx_error'])
    # Use common scaling for the return curves. Reject absurd numerical ranges
    # instead of producing invalid SVG coordinates or misleading clipped plots.
    price_min, price_max = min(p['price'] for p in points), max(p['price'] for p in points)
    returns = [p[k] * 100 for p in points for k in ('exact', 'duration', 'quadratic')]
    bounds = {}
    for name, lo, hi in (('price', price_min, price_max), ('return', min(returns), max(returns))):
        width = finite(hi-lo)
        # The graph is still meaningful for an extremely small, representable range.
        padding = max(width*.07, max(abs(lo), abs(hi), 1e-12)*1e-10)
        low, high = finite(lo-padding), finite(hi+padding)
        span = finite(high-low)
        if span <= 0:
            raise ValueError('plot axis collapsed; choose a larger range')
        bounds[name] = [low, high]
    return dict(points=points, bounds=bounds, range=range_bp, cashflows=cashflows,
                yield_rate=y, bump_bp=number(data.get('bump_bp',1), 'bump_bp'), result=result)


def fmt(value, digits=4):
    if value != 0 and (abs(value) >= 1e7 or abs(value) < 10**(-digits)):
        return f'{value:.{digits}g}'
    return f'{value:,.{digits}f}'


def x_pos(bp, limit):
    return LEFT + (bp+limit)/(2*limit)*(RIGHT-LEFT)


def y_pos(value, limits):
    lo, hi = limits
    return BOTTOM - (value-lo)/(hi-lo)*(BOTTOM-TOP)


def plot(model, mode):
    limits = model['bounds'][mode]; radius = model['range']
    curves = [('price', COLORS['exact'], '')] if mode == 'price' else [
        ('exact', COLORS['exact'], ''), ('duration', COLORS['duration'], '8 6'),
        ('quadratic', COLORS['quadratic'], '3 4')]
    to_value = lambda p,k: p[k] if mode == 'price' else 100*p[k]
    # Draw all ticks (4 intervals) using backend scale; static paths are visual even with JS off.
    axes=[]
    for i in range(5):
        val=limits[0]+(limits[1]-limits[0])*i/4; yy=y_pos(val,limits)
        label=fmt(val,3) + ('%' if mode=='return' else '')
        axes.append(f'<line x1="{LEFT}" y1="{yy:.3f}" x2="{RIGHT}" y2="{yy:.3f}" class="grid"/><text x="{LEFT-9}" y="{yy+4:.3f}" text-anchor="end">{html.escape(label)}</text>')
    for bp in (-radius,-radius/2,0,radius/2,radius):
        xx=x_pos(bp,radius); label=f'{bp:+g}' if bp else '0'
        axes.append(f'<line x1="{xx:.3f}" y1="{TOP}" x2="{xx:.3f}" y2="{BOTTOM}" class="grid"/><text x="{xx:.3f}" y="{BOTTOM+20}" text-anchor="middle">{label}</text>')
    graph=[]
    middle=model['points'][radius]
    for k, color, dash in curves:
        points=' '.join(f'{"M" if i==0 else "L"}{x_pos(p["bp"],radius):.2f},{y_pos(to_value(p,k),limits):.2f}' for i,p in enumerate(model['points']))
        graph.append(f'<path d="{points}" fill="none" stroke="{color}" stroke-width="2.4" stroke-dasharray="{dash}" vector-effect="non-scaling-stroke"/>')
    graph.append(f'<line id="{mode}-guide" x1="{x_pos(0,radius):.2f}" x2="{x_pos(0,radius):.2f}" y1="{TOP}" y2="{BOTTOM}" stroke="#4b5563" stroke-width="1.5" stroke-dasharray="5 4"/>')
    for k,color,dash in curves:
        graph.append(f'<circle id="{mode}-{k}" cx="{x_pos(0,radius):.2f}" cy="{y_pos(to_value(middle,k),limits):.2f}" r="4" fill="{color}" stroke="white" stroke-width="1.8"/>')
    title='Exact yield–price curve' if mode=='price' else 'Return under parallel yield shocks'
    desc='Exact continuously discounted price as yield changes.' if mode=='price' else 'Exact repricing, duration-only and duration-plus-convexity approximations. All three curves meet at zero shock.'
    return f'<svg viewBox="0 0 710 276" width="710" height="276" role="img" aria-labelledby="{mode}-title {mode}-desc"><title id="{mode}-title">{title}</title><desc id="{mode}-desc">{desc}</desc>{"".join(axes)}{"".join(graph)}<text x="{(LEFT+RIGHT)/2}" y="267" text-anchor="middle">Parallel change in yield (basis points)</text></svg>'


def signed(v, suffix='', digits=4):
    prefix='+' if v>0 else ''
    return prefix + fmt(v,digits) + suffix


def render(data, range_bp=300):
    model=report_data(data,range_bp)
    r=model['result']
    cashrows=''.join(f'<tr><td>{i}</td><td>{fmt(t,4)}</td><td>{fmt(a,4)}</td></tr>' for i,(t,a) in enumerate(model['cashflows'],1))
    scenarios=''.join(f'<tr><td>{signed(number(s["shock_bp"],"shock_bp")," bp",2)}</td><td>{signed(s["exact_return"]*100,"%")}</td><td>{signed(s["duration_only_return"]*100,"%")}</td><td>{signed(s["duration_convexity_return"]*100,"%")}</td><td>{signed(s["approx_error"]*1e4," bp")}</td></tr>' for s in r['scenarios']) or '<tr><td colspan="5">No scenarios supplied.</td></tr>'
    # Only generated numeric data serialized into script elements. No user strings or network URLs.
    payload=json.dumps(dict(points=model['points'], bounds=model['bounds'], range=range_bp, base_yield=model['yield_rate']),allow_nan=False,separators=(',',':')).replace('<','\\u003c')
    values={
        'BASE':fmt(r['base_price'],4),'YIELD':fmt(model['yield_rate']*100,4),
        'DURATION':fmt(r['effective_duration_years'],4),'CONVEXITY':fmt(r['effective_convexity_years_squared'],4),
        'RANGE':str(range_bp),'BUMP':fmt(model['bump_bp'],4),
        'PLOT_PRICE':plot(model,'price'),'PLOT_RETURN':plot(model,'return'),
        'SCENARIOS':scenarios,'CASHFLOWS':cashrows,'PAYLOAD':payload,
    }
    return _replace(TEMPLATE,values)


def _replace(template, values):
    import re
    return re.sub(r'\[\[([A-Z_]+)\]\]',lambda m:values[m.group(1)],template)


TEMPLATE='''<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Duration &amp; convexity | Yield shock lab</title>
<style>
:root{color-scheme:light;--ink:#142d36;--sub:#425b64;--bg:#f3f7f7;--edge:#bfced1;--card:#fff;--accent:#145b82;--amber:#96601c;--violet:#673ab7}
*{box-sizing:border-box}body{margin:0;color:var(--ink);background:var(--bg);font:16px/1.55 system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
main{max-width:1400px;margin:auto;padding:32px clamp(12px,3vw,44px) 44px}header{border-top:5px solid #145b82;margin-bottom:22px;padding-top:23px;display:flex;justify-content:space-between;gap:20px;align-items:flex-start;flex-wrap:wrap}
.kicker{font-size:.75rem;text-transform:uppercase;letter-spacing:.14em;font-weight:800;color:var(--accent)}h1{margin:.16em 0;font-size:clamp(1.8rem,4vw,2.8rem);line-height:1.12;letter-spacing:-.03em}h2{margin:.15em 0 .35em;font-size:1.2rem;line-height:1.25}p{margin:.4em 0;color:var(--sub)}.status{border:1px solid var(--edge);border-radius:100px;padding:6px 12px;font-size:.85rem;color:#205b48;background:#e6f2ec;font-weight:700}
.kpis,.live{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin:14px 0}.metric,.panel,.control{background:var(--card);border:1px solid var(--edge);border-radius:12px;padding:16px}.metric span{display:block;font-size:.8rem;text-transform:uppercase;letter-spacing:.07em;color:var(--sub);font-weight:650}.metric b{font-size:clamp(1.1rem,2.3vw,1.6rem);font-variant-numeric:tabular-nums;display:block;overflow-wrap:anywhere}.metric small{color:var(--sub);font-size:.8rem}
.control{margin:20px 0 14px}.control-head{display:flex;justify-content:space-between;align-items:center;gap:20px;flex-wrap:wrap}.control-head label{font-weight:750;font-size:1.15rem}.pill{color:#0a4a6b;font-variant-numeric:tabular-nums;font-weight:800;background:#e6f0f5;padding:6px 12px;border-radius:6px}.sliderline{display:flex;align-items:center;gap:12px}.sliderline input{width:100%;accent-color:#145b82;cursor:pointer;min-height:40px}.sliderline span{font-size:.85rem;white-space:nowrap;color:var(--sub)}.buttons{display:flex;flex-wrap:wrap;gap:6px}button{background:white;border:1px solid #829a9f;border-radius:6px;padding:7px 12px;color:#17495e;font-weight:700;cursor:pointer}button:hover{background:#edf5f7}button:focus-visible,input:focus-visible,a:focus-visible{outline:3px solid #a21caf;outline-offset:3px}
.charts{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}.panel{min-width:0}.panel svg{width:100%;height:auto;display:block;overflow:visible}.panel svg text{fill:#405962;font-size:11px;font-variant-numeric:tabular-nums}.grid{stroke:#dbe4e6;stroke-width:1}.legend{display:flex;gap:16px;align-items:center;flex-wrap:wrap;margin-top:10px;font-size:.84rem;color:var(--sub)}.legend i{display:inline-block;width:26px;border-top:3px solid var(--accent);margin-right:5px;vertical-align:middle}.legend .duration{border-top:3px dashed var(--amber)}.legend .quadratic{border-top:3px dotted var(--violet)}
.tables{display:grid;grid-template-columns:minmax(0,2fr) minmax(0,1fr);gap:14px;margin-top:14px}.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:.88rem;white-space:nowrap;font-variant-numeric:tabular-nums}caption{text-align:left;color:var(--sub);font-size:.83rem;margin:4px 0 8px}th,td{border-bottom:1px solid #dce5e6;padding:10px 8px;text-align:right}th:first-child,td:first-child{text-align:left}thead th{font-size:.74rem;text-transform:uppercase;color:var(--sub);letter-spacing:.04em;background:#f1f5f5}tr:last-child td{border-bottom:0}footer{margin-top:14px;padding:16px;background:#e8f0f0;border-radius:12px;color:var(--sub);font-size:.9rem}footer strong{color:var(--ink)}code{overflow-wrap:anywhere}noscript{display:block;padding:12px;background:#fff3c6;border:1px solid #b78b28}
@media(max-width:900px){.charts,.tables{grid-template-columns:1fr}.kpis,.live{grid-template-columns:repeat(2,minmax(0,1fr))}}@media(max-width:480px){.metric,.control,.panel{padding:12px}.sliderline{gap:6px}.sliderline span{font-size:.7rem}.buttons button{padding:8px 10px}.panel svg text{font-size:12px}}
</style></head>
<body><main>
<header><div><div class="kicker">Fixed income • scenario audit</div><h1>Duration &amp; convexity lab</h1><p>Inspect the pricing curve and measure how much the approximations miss.</p></div><div class="status">Offline / no network</div></header>
<section aria-label="Base model metrics" class="kpis"><div class="metric"><span>Base price</span><b>[[BASE]]</b><small>Cash-flow currency units</small></div><div class="metric"><span>Continuous yield</span><b>[[YIELD]]%</b><small>Annual zero-rate assumption</small></div><div class="metric"><span>Effective duration</span><b>[[DURATION]]</b><small>Years</small></div><div class="metric"><span>Effective convexity</span><b>[[CONVEXITY]]</b><small>Years²</small></div></section>
<noscript>JavaScript is disabled. Both plots and the supplied scenario table remain available. Enable local JavaScript only to move the shock marker.</noscript>
<section class="control" aria-label="Selected scenario">
<div class="control-head"><label for="shock">Parallel yield shock</label><output class="pill" id="shock-label" for="shock" aria-live="polite">0 bp</output></div>
<div class="sliderline"><span>−[[RANGE]] bp</span><input type="range" id="shock" min="-[[RANGE]]" max="[[RANGE]]" step="1" value="0" aria-describedby="shock-help"><span>+[[RANGE]] bp</span></div>
<p id="shock-help">Arrow keys move by 1 bp. All exact and approximate values are precomputed by Python for each integer bp in the chart range.</p>
<div class="buttons" aria-label="Scenario shortcuts"><button type="button" data-bp="-100">−100 bp</button><button type="button" data-bp="-50">−50 bp</button><button type="button" data-bp="0">Reset</button><button type="button" data-bp="50">+50 bp</button><button type="button" data-bp="100">+100 bp</button></div>
<div class="live"><div class="metric"><span>Shocked yield</span><b id="shock-yield">[[YIELD]]%</b></div><div class="metric"><span>Exact price</span><b id="shock-price">[[BASE]]</b></div><div class="metric"><span>Exact return</span><b id="shock-return">0%</b></div><div class="metric"><span>Quadratic error</span><b id="shock-error">0 bp</b><small>Approximation minus exact return</small></div></div>
<div class="scroll"><table><caption>Selected shock details</caption><thead><tr><th scope="col">Method</th><th scope="col">Return vs base</th><th scope="col">Error vs exact (bp)</th></tr></thead><tbody><tr><th scope="row">Exact repricing</th><td id="selected-exact">0%</td><td>0</td></tr><tr><th scope="row">Duration only</th><td id="selected-linear">0%</td><td id="selected-linear-error">0</td></tr><tr><th scope="row">Duration + convexity</th><td id="selected-quad">0%</td><td id="selected-quad-error">0</td></tr></tbody></table></div></section>
<section class="charts" aria-label="Plots"><article class="panel"><h2>01 / Exact price–yield curve</h2><p>Price in input currency units. A rising yield lowers the present value of nonnegative fixed cash flows.</p>[[PLOT_PRICE]]<div class="legend"><span><i></i>Exact price</span></div></article>
<article class="panel"><h2>02 / Return approximation</h2><p>All lines use the same scale and horizontal shock axis. Large shocks can expose approximation error.</p>[[PLOT_RETURN]]<div class="legend"><span><i></i>Exact return</span><span><i class="duration"></i>Duration only</span><span><i class="quadratic"></i>Duration + convexity</span></div></article></section>
<section class="tables"><article class="panel"><h2>Input scenario table</h2><div class="scroll"><table><caption>Scenario calculations from the supplied JSON; shocks may lie outside the interactive chart range.</caption><thead><tr><th scope="col">Shock</th><th scope="col">Exact return</th><th scope="col">Duration</th><th scope="col">Dur. + conv.</th><th scope="col">Quadratic error</th></tr></thead><tbody>[[SCENARIOS]]</tbody></table></div></article>
<article class="panel"><h2>Input cash flows</h2><div class="scroll"><table><caption>Nonnegative cash flows in one currency.</caption><thead><tr><th scope="col">#</th><th scope="col">Years</th><th scope="col">Amount</th></tr></thead><tbody>[[CASHFLOWS]]</tbody></table></div></article></section>
<footer><strong>Model assumptions.</strong> <code>P(y) = Σ CF × exp(−y × t)</code>. Yield and shocks use annual continuous compounding; the central difference bump is [[BUMP]] bp. First-order return is <code>−D×Δy</code>; second-order return adds <code>0.5×C×Δy²</code>. Duration and convexity are finite differences at the base, not analytic guarantees. No embedded options, changing cash flows, credit spreads, curve-shape changes, trading costs or market data. This is a deterministic developer and educational tool, not advice. The file contains only the input and calculations; review before sharing private cash flows.</footer>
</main>
<script id="chart-data" type="application/json">[[PAYLOAD]]</script>
<script>
'use strict';
const model=JSON.parse(document.getElementById('chart-data').textContent);
const shock=document.getElementById('shock');
const updateText=(id,s)=>{ document.getElementById(id).textContent=s; };
const fmt=(n,d=4)=> n!==0 && (Math.abs(n)>=1e7||Math.abs(n)<Math.pow(10,-d)) ? n.toPrecision(d) : n.toLocaleString('en-US',{minimumFractionDigits:d,maximumFractionDigits:d});
const signed=(n,s='',d=4)=> (n>0?'+':'')+fmt(n,d)+s;
const sx=(bp)=>82+(bp+model.range)/(2*model.range)*(680-82);
const sy=(v,mode)=>228-(v-model.bounds[mode][0])/(model.bounds[mode][1]-model.bounds[mode][0])*(228-18);
const circle=(id,x,y)=>{const marker=document.getElementById(id); marker.setAttribute('cx',x.toFixed(2)); marker.setAttribute('cy',y.toFixed(2));};
function update(){
    const bp=Number(shock.value), p=model.points[bp+model.range], x=sx(bp);
    updateText('shock-label',(bp>0?'+':'')+bp+' bp');
    shock.setAttribute('aria-valuetext',(bp>0?'+':'')+bp+' basis points');
    updateText('shock-yield',fmt((model.base_yield+bp/10000)*100)+'%');
    updateText('shock-price',fmt(p.price)); updateText('shock-return',signed(p.exact*100,'%'));
    updateText('shock-error',signed(p.error_bp,' bp'));
    updateText('selected-exact',signed(p.exact*100,'%')); updateText('selected-linear',signed(p.duration*100,'%'));
    updateText('selected-linear-error',signed((p.duration-p.exact)*10000));
    updateText('selected-quad',signed(p.quadratic*100,'%')); updateText('selected-quad-error',signed(p.error_bp));
    for(const mode of ['price','return']){const guide=document.getElementById(mode+'-guide'); guide.setAttribute('x1',x.toFixed(2)); guide.setAttribute('x2',x.toFixed(2));}
    circle('price-price',x,sy(p.price,'price'));
    for(const key of ['exact','duration','quadratic']) circle('return-'+key,x,sy(p[key]*100,'return'));
}
shock.addEventListener('input',update);
for(const btn of document.querySelectorAll('[data-bp]')){
    const bp=Number(btn.dataset.bp);
    if(Math.abs(bp)>model.range) { btn.disabled=true; continue; }
    btn.addEventListener('click',()=>{shock.value=String(bp);update();});
}
update();
</script></body></html>'''


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input',help='input JSON file or - for stdin')
    parser.add_argument('--output',required=True,help='output HTML path')
    parser.add_argument('--range-bp',type=int,default=300,help='symmetric integer-bp chart range (10–2000; default 300)')
    args=parser.parse_args(argv)
    try:
        raw=sys.stdin.read() if args.input=='-' else Path(args.input).read_text(encoding='utf-8')
        data=json.loads(raw)
        if not isinstance(data,dict): raise ValueError('input must be an object')
        output=render(data,args.range_bp)
        path=Path(args.output)
        path.write_text(output,encoding='utf-8')
    except (ValueError, TypeError, KeyError, ArithmeticError, OSError) as error:
        print(f'error: {error}',file=sys.stderr)
        return 2
    return 0


if __name__=='__main__':
    raise SystemExit(main())
