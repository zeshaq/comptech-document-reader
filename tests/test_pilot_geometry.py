"""Small exhaustive and analytic checks independent of the pilot solver."""
from fractions import Fraction
from itertools import permutations, product
import random
import unittest

from bench.pilot.geometry import Budget, assignment, intersection, match, shape


def box(left, right):
    return shape([left, 0, right, 5], 100, 10)


class PilotGeometryTests(unittest.TestCase):
    def test_cardinality_before_overlap_then_maximum_total(self):
        ref = [box(2, 12), box(5, 15)]
        # Greedy would consume the 9/11 edge and lose a qualifying pair.
        self.assertEqual(match(ref, [box(3, 13), box(0, 10)], Budget())[0], {0: 1, 1: 0})
        # All four edges qualify. The cross assignment has the greater total.
        self.assertEqual(match(ref, [ref[1], ref[0]], Budget())[0], {0: 1, 1: 0})
        self.assertEqual(match(ref, [box(0, 4), ref[0]], Budget())[0], {0: 1})
        self.assertEqual(match([ref[0]], [box(2, 7)], Budget())[0], {0: 0})
        self.assertEqual(match([ref[0]], [box(2, 6)], Budget())[0], {})
        self.assertEqual(match([ref[0]], [box(12, 22)], Budget()), ({}, set()))

    def test_small_graphs_against_brute_force(self):
        rng = random.Random(19)
        for n, m in product(range(1, 6), repeat=2):
            for _ in range(200):
                weights = {(i, j): Fraction(rng.randint(20, 40), 40)
                           for i, j in product(range(n), range(m)) if rng.random() < .45}

                def value(pairs):
                    ratios = [weights[p] for p in pairs if p in weights]
                    return len(ratios), sum(ratios)

                # Zero-weight filler columns permit leaving a reference unmatched.
                best = max(value(enumerate(cols)) for cols in permutations(range(max(n, m)), n))
                chosen = assignment(weights, Budget())
                self.assertEqual(len(chosen), len(set(chosen.values())))
                self.assertEqual(value(chosen.items()), best)
                self.assertEqual(assignment(dict(reversed(weights.items())), Budget()), chosen)

    def test_fractional_clipping_orientation_and_exact_half(self):
        a = shape([[0, 0], [0, 10], [10, 0]], 10, 10)
        b = shape([[0, 0], [10, 0], [5, 10]], 10, 10)
        self.assertEqual(intersection(a, b), Fraction(200, 3))
        self.assertEqual(intersection(b, a), Fraction(200, 3))
        self.assertEqual(match([a], [b], Budget())[0], {0: 0})
        square = shape([0, 0, 10, 10], 10, 10)
        self.assertEqual(match([a], [square], Budget())[0], {0: 0})
        other = shape([[10, 10], [10, 0], [0, 10]], 10, 10)
        # Identical envelopes, no common interior.
        self.assertEqual(match([a], [other], Budget()), ({}, set()))
        self.assertFalse(a.contains(other))
        self.assertTrue(square.contains(a))
        self.assertTrue(a.contains(shape([1, 1, 5, 5], 10, 10)))

    def test_invalid_and_crossing_shapes(self):
        for value in (None, [0, 0, 1], [False, 0, 1, 1], [0, 0, 0, 1], [1, 1, 3.0, 3],
                      [-1, 2, 1, 4], [0, 1, 20, 4], [[1, 1], [2, 2], [3, 3]],
                      [[0, 0], [5, 0], [5, 5], [0, 0]], [[0, 0], [2, 0], [1, 1], [2, 4]],
                      [[5, 0], [8, 9], [0, 3], [10, 3], [2, 9]],
                      [[0, 0], [4, 5], [5, 1], [0, 4]], [[0, 0], [3, 0], [5, True]]):
            with self.subTest(value=value), self.assertRaises(ValueError):
                shape(value, 10, 10)

    def test_explicit_resource_limits(self):
        tri = shape([[0, 0], [3, 3], [3, 0]], 10, 10)
        for budget in (Budget(clips=0), Budget(candidates=0), Budget(assignment=1)):
            with self.assertRaises(ValueError):
                match([tri]*2, [tri]*2, budget)
        with self.assertRaises(ValueError):
            match([tri]*129, [tri]*129, Budget())
        big = Fraction(2**4100-1, 2**4100)
        with self.assertRaises(ValueError):
            assignment({(0, 0): big, (0, 1): big, (1, 0): big}, Budget())
