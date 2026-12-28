"""Offline checks for the synthetic support-ticket dataset."""

import re
import unittest
from collections import Counter

from examples import desk_task as desk


class DeskTests(unittest.TestCase):
    def test_balanced_reproducible_batches(self):
        for split, size in (("train", 144), ("valid", 18), ("test", 48)):
            rows = desk.cases(split)
            self.assertEqual(rows, desk.cases(split))
            self.assertEqual(len(rows), size)
            self.assertEqual(len({request for request, _ in rows}), size)
            triples = [tuple(label for _, label in rows[i:i+3]) for i in range(0, size, 3)]
            self.assertGreater(len(set(triples)), 1)
            for triple in triples:
                self.assertCountEqual(triple, desk.ACTIONS)
        with self.assertRaises(ValueError):
            desk.cases("typo")

    def test_disjoint_phrases_products_and_no_answer_leakage(self):
        seen_items, seen_phrases = set(), set()
        for split in ("train", "valid", "test"):
            items = desk.ITEMS[split]
            item_pattern = re.compile(r"\b(" + "|".join(map(re.escape, items)) + r")\b")
            self.assertTrue(seen_items.isdisjoint(items))
            seen_items.update(items)
            products = {label: Counter() for label in desk.ACTIONS}
            phrases = set()
            for request, label in desk.cases(split):
                for answer in desk.ACTIONS:
                    self.assertNotIn(answer, request.lower())
                item, = item_pattern.findall(request)
                products[label][item] += 1
                phrases.add(item_pattern.sub("{}", request))
            self.assertTrue(seen_phrases.isdisjoint(phrases))
            seen_phrases.update(phrases)
            for counts in products.values():
                self.assertEqual(counts, products[desk.ACTIONS[0]])
            if split == "test":
                self.assertEqual(len(phrases), 48)
                self.assertEqual(products["delivery"], Counter(items))
