import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bot  # noqa: E402


class BotTests(unittest.TestCase):
    def test_client_order_id(self):
        self.assertEqual(bot.client_order_id("ABCDEF12", 3), "mf1.abcdef12.3")

    def test_order_plan_equal_weight(self):
        plan = bot.order_plan(100000.0)
        self.assertEqual(len(plan), len(bot.BASKET))
        self.assertEqual({o["symbol"] for o in plan}, set(bot.BASKET))
        self.assertTrue(all(o["notional"] == "7500.00" for o in plan))
        self.assertTrue(all(o["asset_class"] == "stock" for o in plan))

    def test_order_plan_rejects_empty(self):
        self.assertEqual(bot.order_plan(0), [])
        self.assertEqual(bot.order_plan(1000, symbols=()), [])


if __name__ == "__main__":
    unittest.main()
