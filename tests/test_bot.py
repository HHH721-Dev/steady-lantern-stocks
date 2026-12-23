"""Unit tests for the Steady Lantern bot (stdlib unittest only)."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import bot  # noqa: E402


class BotTests(unittest.TestCase):
    def test_client_order_id_format(self):
        self.assertEqual(bot.client_order_id("ABCDEF12", 3), "mf1.abcdef12.3")
        with self.assertRaises(ValueError):
            bot.client_order_id("xyz", 1)
        with self.assertRaises(ValueError):
            bot.client_order_id("abcdef12", 0)

    def test_order_plan_equal_weight(self):
        plan = bot.order_plan(100000.0)
        self.assertEqual(len(plan), len(bot.BASKET))
        self.assertEqual({o["symbol"] for o in plan}, set(bot.BASKET))
        self.assertTrue(all(o["notional"] == "7500.00" for o in plan))
        self.assertTrue(all("client_order_id" not in o for o in plan))

    def test_order_plan_empty_or_zero_funds(self):
        self.assertEqual(bot.order_plan(0), [])
        self.assertEqual(bot.order_plan(-100.0), [])
        self.assertEqual(bot.order_plan(1000.0, symbols=[]), [])
        self.assertEqual(bot.order_plan(0.01), [])

    def test_order_plan_fields_and_tags(self):
        plan = bot.order_plan(100000.0, commit8="abcdef12")
        self.assertEqual(plan[0]["client_order_id"], "mf1.abcdef12.1")
        self.assertEqual(plan[-1]["client_order_id"], "mf1.abcdef12.12")
        for order in plan:
            self.assertEqual(order["side"], "buy")
            self.assertEqual(order["type"], "market")
            self.assertEqual(order["asset_class"], "stock")
            self.assertEqual(order["time_in_force"], "day")
            self.assertRegex(order["notional"], r"^\d+\.\d{2}$")

    def test_order_plan_custom_universe_and_fraction(self):
        plan = bot.order_plan(100000.0, symbols=("SPY", "AAPL"),
                              invest_frac=0.5)
        self.assertEqual([o["symbol"] for o in plan], ["SPY", "AAPL"])
        self.assertTrue(all(o["notional"] == "25000.00" for o in plan))
        with self.assertRaises(ValueError):
            bot.order_plan(100000.0, invest_frac=1.5)

    def test_retry_classification(self):
        self.assertTrue(bot.is_retryable_error(bot.ApiError("x")))
        self.assertTrue(bot.is_retryable_error(bot.ApiError("x", 503)))
        self.assertTrue(bot.is_retryable_error(
            bot.ApiError("HTTP 422 session_closed", 422)))
        self.assertFalse(bot.is_retryable_error(bot.ApiError("x", 401)))
        self.assertFalse(bot.is_retryable_error(bot.ApiError("x", 422)))
        self.assertFalse(bot.is_retryable_error(RuntimeError("state mismatch")))

    def test_main_copies_receipt_offline(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ,
                       PREDICTED_OUTPUT_DIR=tmp,
                       RACE_COMMIT8="abcdef12")
            done = subprocess.run(
                [sys.executable, str(ROOT / "main.py")],
                env=env, capture_output=True, text=True, timeout=30)
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertIn("abcdef12", done.stdout)
            copied = Path(tmp) / "PREDICTED.json"
            self.assertEqual(copied.read_bytes(),
                             (ROOT / "PREDICTED.json").read_bytes())


if __name__ == "__main__":
    unittest.main()
