"""Regression checks for the offline report and the original CLI."""
import json
import math
import subprocess
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path
from report import render, report_data, main, x_pos, y_pos, LEFT, RIGHT, TOP, BOTTOM
from duration_convexity_lab import run


class Inspect(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.payload = ''
        self.in_json = False
        self.ids = []
        self.remote = []
        self.paths = []
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if attrs.get('id'):
            self.ids.append(attrs['id'])
        self.in_json = tag == 'script' and attrs.get('id') == 'chart-data'
        if tag == 'path':
            self.paths.append(attrs.get('d', ''))
        self.remote.extend((tag,k,v) for k,v in attrs.items()
                           if k in ('src','href','action') and v and ':' in v)

    def handle_data(self, data):
        if self.in_json:
            self.payload += data

    def handle_endtag(self, tag):
        if tag == 'script':
            self.in_json = False


class TestReport(unittest.TestCase):
    fixture = dict(cashflows=[dict(years=5,amount=100)],continuous_yield=0,
                   bump_bp=1,scenario_bp=[100,-100,500])

    def test_hand_checked_zero_coupon(self):
        # P(0)=100, P(0.01)=100*exp(-0.05)=95.1229424500714.
        # Analytical duration=5, convexity=25, linear return=-5%, quadratic=-4.875%.
        m=report_data(self.fixture,100)
        p=m['points'][-1]
        self.assertAlmostEqual(p['price'],95.1229424500714,12)
        self.assertAlmostEqual(p['exact'],-0.048770575499286,13)
        self.assertAlmostEqual(p['duration'],-.05,8)
        self.assertAlmostEqual(p['quadratic'],-.04875,8)
        self.assertAlmostEqual(p['error_bp'],.20575499286,3)

    def test_grid_all_integer_bp(self):
        m=report_data(self.fixture,10)
        self.assertEqual([p['bp'] for p in m['points']],list(range(-10,11)))
        self.assertEqual(m['points'][10]['price'],100)
        self.assertEqual(m['points'][10]['exact'],0)
        self.assertEqual(m['points'][10]['quadratic'],0)

    def test_common_scale(self):
        m=report_data(self.fixture,500)
        lo,hi=m['bounds']['return']
        for p in m['points']:
            self.assertTrue(all(lo<100*p[k]<hi for k in ('exact','duration','quadratic')))
        self.assertEqual(x_pos(-500,500),LEFT)
        self.assertEqual(x_pos(500,500),RIGHT)
        self.assertAlmostEqual(y_pos(lo,[lo,hi]),BOTTOM)
        self.assertAlmostEqual(y_pos(hi,[lo,hi]),TOP)

    def test_report_is_offline_and_accessible(self):
        text=render(self.fixture,100); page=Inspect(text)
        self.assertFalse(page.remote)
        self.assertEqual(len(page.paths),4)
        self.assertTrue(all('nan' not in p.lower() and 'inf' not in p.lower() for p in page.paths))
        self.assertEqual(len(page.ids),len(set(page.ids)))
        for needle in ('lang="en"','aria-live="polite"','type="range"','for="shock"','<noscript>','Return approximation','Input cash flows','Model assumptions','outside the interactive chart range'):
            self.assertIn(needle,text)
        embedded=json.loads(page.payload)
        self.assertEqual(embedded['points'][100]['exact'],0)
        self.assertAlmostEqual(embedded['points'][200]['price'],95.1229424500714)
        self.assertIn('+500.00 bp',text) # scenario outside visual range still disclosed

    def test_deterministic_report(self):
        self.assertEqual(render(self.fixture,100),render(self.fixture,100))

    def test_invalid_ranges(self):
        for bad in (0,9,2001,10.1,True):
            with self.subTest(bad=bad),self.assertRaises(ValueError):report_data(self.fixture,bad)

    def test_negative_yield_curve(self):
        d=dict(self.fixture,continuous_yield=-.02)
        m=report_data(d,100)
        self.assertGreater(m['points'][100]['price'],100)
        self.assertGreater(m['points'][0]['price'],m['points'][-1]['price'])

    def test_small_values_no_collapsed_chart(self):
        d=dict(self.fixture,cashflows=[dict(years=.001,amount=21)])
        m=report_data(d,10)
        for b in m['bounds'].values():self.assertLess(b[0],b[1])

    def test_cli_writes_and_preserves_original(self):
        root=Path(__file__).parent
        raw=(root/'example.json').read_text()
        with tempfile.TemporaryDirectory() as d:
            output=Path(d)/'test.html'
            process=subprocess.run([sys.executable,str(root/'report.py'),'-','--output',str(output),'--range-bp','50'],input=raw,text=True,capture_output=True)
            self.assertEqual(process.returncode,0,process.stderr)
            self.assertTrue(output.is_file())
            o=subprocess.run([sys.executable,str(root/'duration_convexity_lab.py'),'-'],input=raw,text=True,capture_output=True)
            self.assertEqual(o.returncode,0,o.stderr)
            self.assertEqual(json.loads(o.stdout),run(json.loads(raw)))

    def test_cli_invalid_input_no_artifact(self):
        with tempfile.TemporaryDirectory() as d:
            output=Path(d)/'test.html'
            input_=Path(d)/'bad.json'; input_.write_text('[]')
            self.assertEqual(main([str(input_),'--output',str(output)]),2)
            self.assertFalse(output.exists())


if __name__=='__main__':unittest.main()
