import gzip
import hashlib
import random
import unittest

from qvsc.marketsplit import leaderboard
from qvsc.marketsplit.generators import planted
from qvsc.marketsplit.instance import format_instance, parse_instance, parse_solution
from qvsc.marketsplit.registry import instance_path, load_hidden, load_index
from qvsc.marketsplit.verify import gap, verify

SMALL = """# comment
2 3
1 2 3 3
4 5 6
 9
# Solution: 1 0 1
"""


class TestInstance(unittest.TestCase):
    def test_parse_wrapped_rows_and_comments(self):
        inst = parse_instance(SMALL)
        self.assertEqual((inst.m, inst.n), (2, 3))
        self.assertEqual(inst.A, ((1, 2, 3), (4, 5, 6)))
        self.assertEqual(inst.b, (3, 9))
        self.assertEqual(parse_instance(format_instance(inst)), inst)

    def test_solution_formats(self):
        self.assertEqual(parse_solution("101\n"), [1, 0, 1])
        self.assertEqual(parse_solution("1 0 1"), [1, 0, 1])
        self.assertEqual(parse_solution("# Objective value = 0\nx#1 1\nx#3 1\n", 3), [1, 0, 1])
        with self.assertRaises(ValueError):
            parse_solution("1 2 1")

    def test_verify(self):
        inst = parse_instance(SMALL)
        v = verify(inst, [1, 0, 1])  # rows: 4 vs 3, 10 vs 9
        self.assertTrue(v.valid)
        self.assertFalse(v.feasible)
        self.assertEqual((v.l1, v.l2, v.violated), (2, 2, 2))
        self.assertAlmostEqual(gap(inst, v), 2 / 12)
        self.assertTrue(verify(inst, [0, 0, 1]).valid)
        self.assertFalse(verify(inst, [1, 0]).valid)
        self.assertTrue(verify(parse_instance("1 2\n2 3 3\n"), [0, 1]).feasible)


class TestGenerator(unittest.TestCase):
    def test_planted_is_feasible_and_reproducible(self):
        for m, D in ((3, 50), (8, 200), (12, 100)):
            inst, x = planted(m, 10 * (m - 1), D, random.Random(7))
            self.assertTrue(verify(inst, x).feasible)
            self.assertTrue(all(0 <= a <= D - 1 for row in inst.A for a in row))
            self.assertEqual(planted(m, 10 * (m - 1), D, random.Random(7)), (inst, x))


class TestRegistry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.idx = load_index()

    def test_counts(self):
        fam = [r["family"] for r in self.idx.values()]
        self.assertEqual(fam.count("qoblib"), 156)
        self.assertEqual(fam.count("hidden"), 72)
        tracks = [t for r in self.idx.values() for t in r["tracks"]]
        self.assertEqual((tracks.count("solved"), tracks.count("open")), (115, 41))

    def test_files_match_hashes(self):
        for name, r in self.idx.items():
            with gzip.open(instance_path(name, r["family"]), "rb") as fh:
                self.assertEqual(hashlib.sha256(fh.read()).hexdigest(), r["sha256"], name)

    def test_hidden_files_do_not_contain_the_solution(self):
        hidden = load_hidden()
        self.assertEqual(len(hidden), 72)
        for name in hidden:
            with gzip.open(instance_path(name), "rt") as fh:
                self.assertNotIn("Solution:", fh.read())


class TestLeaderboard(unittest.TestCase):
    def test_check_passes(self):
        self.assertEqual(leaderboard.main(["--check"]), 0)

    def test_qoblib_rows_are_rechecked(self):
        idx = load_index()
        rows = {e.id: e for e in leaderboard.load_qoblib(idx)}
        parity = rows["qoblib:20260728_Parity_Twine_Optimizer"]
        self.assertEqual(sum(v.feasible for v in parity.verdicts.values()), 3)
        self.assertEqual(len(parity.verdicts), 10)
        ibm = rows["qoblib:20260826_QHybrid_Verma"]
        self.assertTrue(all(v.feasible for v in ibm.verdicts.values()))
        self.assertEqual(ibm.meta["paradigm"], "hybrid")
        kempke = rows["qoblib:20250715_SchroeppelShamir_Kempke"]
        self.assertEqual((len(kempke.verdicts), sum(kempke.reported.values())), (0, 96))
        self.assertNotIn("qoblib:20260308_Arvak_Hinderink", rows)  # withdrawn by its author

    def test_open_instances_have_no_blind_solution(self):
        idx = load_index()
        wass = {e.id: e for e in leaderboard.load_qoblib(idx)}["qoblib:20250715_Lattice_Wassermann"]
        open_ = {n for n, r in idx.items() if "open" in r["tracks"]}
        self.assertEqual(len(open_), 41)
        self.assertFalse(open_ & set(wass.verdicts))


if __name__ == "__main__":
    unittest.main()
