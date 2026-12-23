"""Unit tests for the momentum live driver."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import momentum  # noqa: E402


class MomentumTests(unittest.TestCase):
    def test_pick_strongest_positive(self):
        self.assertEqual(momentum.momentum_pick({"SOXL": 0.02, "SOXS": -0.02}), "SOXL")
        self.assertIsNone(momentum.momentum_pick({"SOXL": -0.01, "SOXS": 0.0005}))
        self.assertIsNone(momentum.momentum_pick({}))

    def test_order_fields(self):
        buy = momentum.order("SOXL", "buy", notional=1234.5)
        self.assertEqual(buy["notional"], "1234.50")
        self.assertEqual(buy["asset_class"], "stock")
        stop = momentum.order("SOXL", "sell", qty=1.25, order_type="stop",
                              stop_price=40.123)
        self.assertEqual(stop["type"], "stop")
        self.assertEqual(stop["stop_price"], "40.1230")
        self.assertEqual(stop["qty"], "1.250000")


if __name__ == "__main__":
    unittest.main()
