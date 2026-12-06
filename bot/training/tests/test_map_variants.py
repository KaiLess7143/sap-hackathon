"""Focused tests for reproducible mild map variants."""
from __future__ import annotations

import unittest

from bot.training.simulator.map_loader import load_map
from bot.training.simulator.map_variants import generate_map_variant


class MapVariantTests(unittest.TestCase):
    def setUp(self):
        self.base = load_map()

    def test_same_seed_reproduces_economic_values_and_topology(self):
        a = generate_map_variant(self.base, 4102)
        b = generate_map_variant(self.base, 4102)

        self.assertEqual(
            [(z.population, z.store_ids) for z in a.zones],
            [(z.population, z.store_ids) for z in b.zones],
        )
        self.assertEqual(
            [(s.shelf_capacity, s.zone_ids) for s in a.stores],
            [(s.shelf_capacity, s.zone_ids) for s in b.stores],
        )
        self.assertEqual(
            [(s.price_per_unit, s.capacity_per_tick) for s in a.suppliers],
            [(s.price_per_unit, s.capacity_per_tick) for s in b.suppliers],
        )

    def test_values_stay_within_five_percent_and_topology_is_unchanged(self):
        variant = generate_map_variant(self.base, 20261206)

        for original, changed in zip(self.base.zones, variant.zones):
            self.assertLessEqual(abs(changed.population - original.population), original.population * 0.05)
            self.assertEqual(changed.store_ids, original.store_ids)
        for original, changed in zip(self.base.stores, variant.stores):
            self.assertLessEqual(abs(changed.shelf_capacity - original.shelf_capacity), original.shelf_capacity * 0.05)
            self.assertEqual(changed.zone_ids, original.zone_ids)
        for original, changed in zip(self.base.suppliers, variant.suppliers):
            self.assertLessEqual(abs(changed.capacity_per_tick - original.capacity_per_tick), original.capacity_per_tick * 0.05)
            self.assertEqual(changed.price_per_unit, original.price_per_unit)

    def test_generation_does_not_mutate_or_alias_base_map(self):
        before = [(z.population, list(z.store_ids)) for z in self.base.zones]
        variant = generate_map_variant(self.base, 71)
        self.assertEqual(before, [(z.population, z.store_ids) for z in self.base.zones])
        self.assertIsNot(variant.zones[0], self.base.zones[0])
        self.assertIsNot(variant.stores[0], self.base.stores[0])
        self.assertIsNot(variant.suppliers[0], self.base.suppliers[0])

    def test_rejects_variation_outside_mild_envelope(self):
        with self.assertRaises(ValueError):
            generate_map_variant(self.base, 1, max_fraction=0.051)


if __name__ == "__main__":
    unittest.main()
