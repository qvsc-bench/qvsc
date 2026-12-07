"""Literature rows of the MIS track (problems/mis/reference/) and the helpers used to build them."""
import importlib.util
import tempfile
import unittest
from pathlib import Path

from qvsc.mis.fetch import king_edges
from qvsc.mis.graph import Graph
from qvsc.mis.leaderboard import load_reference

ROOT = Path(__file__).resolve().parents[1]

META = """[submission]
method = "test"
paradigm = "{paradigm}"
authors = ["x"]
hardware = "x"
budget = "x"
source = "published samples, rechecked"
link = "https://example.org/paper.pdf#page=3"
where = "Table 1, p. 3"
"""


def importer():
    spec = importlib.util.spec_from_file_location("import_rydberg", ROOT / "problems/mis/scripts/import_rydberg.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class ReferenceTest(unittest.TestCase):
    def load(self, csv_text, paradigm="quantum"):
        # path graph 1-2-3-4: alpha = 2; one instance "p4" with a proven upper bound 2
        idx = {"p4": dict(upper_bound=2, best_known=2)}
        graphs = {"p4": Graph(4, [(0, 1), (1, 2), (2, 3)])}
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "literature" / "row"
            f.mkdir(parents=True)
            (f / "meta.toml").write_text(META.format(paradigm=paradigm))
            (f / "results.csv").write_text(csv_text)
            return load_reference(f, idx, graphs)

    def test_solution_is_rechecked(self):
        s = self.load("instance,solution,shots\np4,1 3,10\n")
        self.assertEqual(s.errors, [])
        self.assertEqual(s.sizes, {"p4": 2})
        self.assertTrue(s.is_reference)
        self.assertEqual(s.id, "ref:literature/row")

    def test_invalid_solution_is_an_error(self):
        s = self.load("instance,solution\np4,1 2\n")
        self.assertEqual(s.sizes, {})
        self.assertTrue(any("both endpoints" in e for e in s.errors))

    def test_shots_without_independent_set_count_as_size_zero(self):
        s = self.load("instance,solution,shots\np4,,25\n")
        self.assertEqual(s.reported, {"p4": 0})
        self.assertEqual(s.size("p4"), 0)

    def test_reported_size_and_blank(self):
        s = self.load("instance,size\np4,2\n")
        self.assertEqual(s.size("p4"), 2)
        self.assertEqual(s.sizes, {})          # reported values never set a record
        s = self.load("instance,size\np4,\n")
        self.assertIn("p4", s.attempted())
        self.assertIsNone(s.size("p4"))

    def test_reported_size_above_upper_bound_is_an_error(self):
        s = self.load("instance,size\np4,3\n")
        self.assertTrue(any("exceeds the proven upper bound" in e for e in s.errors))

    def test_bad_paradigm(self):
        s = self.load("instance,size\np4,2\n", paradigm="magic")
        self.assertTrue(any("paradigm" in e for e in s.errors))

    def test_unknown_instance(self):
        s = self.load("instance,size\nnope,2\n")
        self.assertTrue(any("unknown instance" in e for e in s.errors))


class KingGraphTest(unittest.TestCase):
    def test_square_with_diagonals(self):
        # 2x2 block: every pair of sites is adjacent (4 sides + 2 diagonals)
        self.assertEqual(len(king_edges([(0, 0), (1, 0), (0, 1), (1, 1)])), 6)

    def test_distance_two_is_not_an_edge(self):
        self.assertEqual(king_edges([(0, 0), (2, 0), (2, 2)]), [])

    def test_same_as_importer(self):
        coords = [(x, y) for x in range(4) for y in range(3) if (x + 2 * y) % 5]
        self.assertEqual(king_edges(coords), importer().king_edges(coords))


class FixupTest(unittest.TestCase):
    def test_conflicts_removed_and_set_made_maximal(self):
        fix = importer().fixup_remove_with_check_and_add
        edges = [(0, 1), (1, 2), (2, 3), (3, 4)]          # path of 5 vertices, alpha = 3
        out = fix(edges, [0, 1])                           # conflict on edge (0, 1): 0 is removed
        self.assertEqual(out, [1, 4])                      # then the free vertices by degree: 4 (3 now blocked)
        self.assertEqual(fix(edges, []), [0, 2, 4])        # from empty: lowest degree first


if __name__ == "__main__":
    unittest.main()
