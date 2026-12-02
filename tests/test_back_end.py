"""Tests unitaires du back_end — lancer :  python -m unittest discover -s tests -v"""
import math
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import back_end as be  # noqa: E402

P = dict(be.DEFAULT_PARAMS)


class TestLinkBudget(unittest.TestCase):
    def test_ptx_is_worst_case(self):
        self.assertEqual(be.p_tx(43, 23), 23)

    def test_mapl(self):
        self.assertAlmostEqual(be.mapl(23, -100, 2), 125.0)

    def test_free_space_900MHz_1km(self):
        self.assertAlmostEqual(be.free_space_loss(1, 900), 91.52, places=2)

    def test_radius_inverts_path_loss(self):
        pl0 = be.pl_d0(P)
        R = be.cell_radius(125, pl0, 1, 3.5)
        self.assertAlmostEqual(be.path_loss(R, pl0, 1, 3.5), 125, places=9)
        self.assertAlmostEqual(R, 9.046, places=3)

    def test_fixed_pl_d0(self):
        self.assertEqual(be.pl_d0(dict(P, PL_d0_dB=100)), 100)


class TestReuse(unittest.TestCase):
    def test_valid_patterns(self):
        self.assertEqual(be.valid_patterns(13), [1, 3, 4, 7, 9, 12, 13])
        with self.assertRaises(ValueError):
            be.find_ij(5)

    def test_reuse_ratio(self):
        self.assertAlmostEqual(be.reuse_ratio(7), math.sqrt(21))

    def test_sir_values(self):
        self.assertAlmostEqual(be.sir_db(3, 3.5), 8.92, places=2)
        self.assertAlmostEqual(be.sir_db(7, 3.5), 15.36, places=2)
        self.assertAlmostEqual(be.sir_db(9, 3.5), 17.27, places=2)
        # cohérence dB / linéaire
        self.assertAlmostEqual(10 * math.log10(be.sir_linear(7, 4)), be.sir_db(7, 4))

    def test_worst_case_course(self):
        # TD1 ex.3 : N = 7, gamma = 4, pire cas (q-1)^4 / 6 ≈ 14,4 dB
        self.assertAlmostEqual(be.sir_db_worst_case(7, 4), 14.4, places=1)
        self.assertLess(be.sir_db_worst_case(9, 3.5), be.sir_db(9, 3.5))

    def test_min_pattern(self):
        self.assertEqual(be.min_pattern_for_sir(17, 3.5), 9)
        self.assertEqual(be.min_pattern_for_sir(17, 4.0), 7)


class TestAllocation(unittest.TestCase):
    def check(self, Nf, N, strategy):
        groups = be.allocate_channels(Nf, N, strategy)
        flat = sorted(c for g in groups for c in g)
        self.assertEqual(flat, list(range(1, Nf + 1)))            # aucun canal perdu/dupliqué
        sizes = [len(g) for g in groups]
        self.assertLessEqual(max(sizes) - min(sizes), 1)          # répartition équilibrée
        self.assertEqual(sizes, sorted(sizes, reverse=True))      # restes sur les premiers groupes
        return groups

    def test_all_cases(self):
        for N in (3, 4, 7, 9, 12):
            for s in be.ALLOCATION_STRATEGIES:
                self.check(124, N, s)

    def test_round_robin_no_adjacent(self):
        groups = self.check(124, 7, "round_robin")
        self.assertTrue(all(be.min_adjacent_gap(g) == 7 for g in groups))
        self.assertEqual(groups[0][:3], [1, 8, 15])

    def test_contiguous_blocks(self):
        groups = self.check(124, 7, "contiguous")
        self.assertEqual(groups[0], list(range(1, 19)))
        self.assertTrue(all(be.min_adjacent_gap(g) == 1 for g in groups))


class TestGrid(unittest.TestCase):
    def test_cochannel_distance_equals_D(self):
        for N in (3, 4, 7, 9, 12, 13):
            p = dict(P, N=N, grid_rows=9, grid_cols=9)
            res = be.compute_plan(p)
            self.assertAlmostEqual(res["min_cochannel_distance_km"], res["D_km"], places=6,
                                   msg=f"N={N}")

    def test_all_groups_used_and_neighbours_differ(self):
        for N in (3, 7, 9):
            res = be.compute_plan(dict(P, N=N))
            self.assertEqual({c["group"] for c in res["cells"]}, set(range(N)))
            R = res["R_km"]
            for a in res["cells"]:
                for b in res["cells"]:
                    d = math.hypot(a["x_km"] - b["x_km"], a["y_km"] - b["y_km"])
                    if a is not b and d < 1.01 * math.sqrt(3) * R:
                        self.assertNotEqual(a["group"], b["group"])

    def test_cell_channels_match_group(self):
        res = be.compute_plan(P)
        for c in res["cells"]:
            self.assertEqual(c["channels"], res["groups"][c["group"]])
        self.assertEqual(len(res["cells"]), 49)

    def test_cochannel_ring(self):
        for N in (3, 7, 9):
            for q, r in be.cochannel_ring(N):
                x, y = be.axial_to_xy(q, r)
                self.assertAlmostEqual(math.hypot(x, y), be.reuse_ratio(N))


class TestCapacityAndParams(unittest.TestCase):
    def test_surface_and_subscribers(self):
        self.assertAlmostEqual(be.cell_surface(1), 2.598, places=3)
        res = be.compute_plan(P)
        self.assertAlmostEqual(res["Abonnes_cellule"], res["Surface_cellule_km2"] * 20)

    def test_max_radius_capacity(self):
        R = be.max_radius_for_capacity(13, 20, 0.1)
        self.assertAlmostEqual(be.cell_surface(R) * 20 * 0.1, 13)

    def test_save_load_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "p.json"
            be.save_params(dict(P, N=7), path)
            self.assertEqual(be.load_params(path)["N"], 7)

    def test_invalid_params(self):
        for bad in ({"N": 5}, {"T_act": 1.5}, {"allocation": "x"}, {"Nf": 0}):
            with self.assertRaises(ValueError):
                be.validate_params(dict(P, **bad))


if __name__ == "__main__":
    unittest.main()
