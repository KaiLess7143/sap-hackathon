import unittest

from bot.training.fallback_guard import bid_amount, decide


class FallbackGuardTests(unittest.TestCase):
    def test_decide(self):
        self.assertTrue(decide("AUCTION", 0, 3))
        self.assertFalse(decide("AUCTION", 0, 4))
        self.assertFalse(decide("AUCTION", 1, 1))
        self.assertFalse(decide("PLAYING", 0, 1))

    def test_bid_amount(self):
        self.assertEqual(bid_amount(100_000, 40_000, False), 46_000)
        self.assertEqual(bid_amount(100_000, 2_000, False), 3_000)
        self.assertEqual(bid_amount(30_000, 40_000, False), 25_000)
        self.assertEqual(bid_amount(100_000, 40_000, True), 95_000)


if __name__ == "__main__":
    unittest.main()
