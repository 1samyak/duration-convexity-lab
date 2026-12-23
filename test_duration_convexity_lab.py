import unittest
from duration_convexity_lab import run


class TestTool(unittest.TestCase):
    def test_zero_coupon_duration(self):
        r=run(dict(cashflows=[dict(years=5,amount=100)],continuous_yield=.03))
        self.assertAlmostEqual(r['effective_duration_years'],5,places=5)
    def test_zero_coupon_convexity(self):
        r=run(dict(cashflows=[dict(years=5,amount=100)],continuous_yield=.03))
        self.assertAlmostEqual(r['effective_convexity_years_squared'],25,places=4)
    def test_positive_shock(self):
        r=run(dict(cashflows=[dict(years=5,amount=100)],continuous_yield=.03,scenario_bp=[100]))
        self.assertLess(r['scenarios'][0]['exact_return'],0)
    def test_convexity_improvement(self):
        r=run(dict(cashflows=[dict(years=10,amount=100)],continuous_yield=.03,scenario_bp=[100]))['scenarios'][0]
        self.assertLess(abs(r['approx_error']),abs(r['duration_only_return']-r['exact_return']))
    def test_bad_bump(self):
        with self.assertRaises(ValueError): run(dict(cashflows=[dict(years=2,amount=100)],continuous_yield=.03,bump_bp=0))
    def test_zero_cashflow(self):
        with self.assertRaises(ValueError): run(dict(cashflows=[dict(years=2,amount=0)],continuous_yield=.03))
    def test_negative_amount(self):
        with self.assertRaises(ValueError): run(dict(cashflows=[dict(years=2,amount=-10)],continuous_yield=.03))


if __name__ == "__main__":
    unittest.main()
