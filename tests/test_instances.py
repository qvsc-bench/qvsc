"""Per-family summaries (qvsc/instances.py), the groups and proofs of the leaderboards, and the generated
blocks of INSTANCES.md (scripts/instances_report.py), on synthetic data."""

import importlib.util
import unittest
from pathlib import Path

from qvsc import instances
from qvsc.maxcut import leaderboard as maxcut
from qvsc.mis import leaderboard as mis
from qvsc.mis.leaderboard import Submission

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("instances_report", ROOT / "scripts" / "instances_report.py")
report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report)


def row(method, paradigm="classical", measured=True, hits=0, with_target=0, attempted=None, tts=None,
        label=None):
    return dict(id=method, method=method, paradigm=paradigm, paradigm_label=label or paradigm, source="s",
                measured=measured, hits=hits, attempted=with_target if attempted is None else attempted,
                with_target=with_target, tts=tts, tts_n=hits, runs="1", n_runs=1)


class FamiliesTest(unittest.TestCase):
    idx = {"a1": dict(family="a", n=10, status="optimal"), "a2": dict(family="a", n=30, status="best-known"),
           "b1": dict(family="b", n=5, status="optimal")}

    def summarize(self, sub, track):
        """Fake main table: checks that the leaderboard sees only the group, under the group's track."""
        for r in sub.values():
            self.assertEqual(r["tracks"], [track])
        k = len(sub)
        return [row("exact", hits=k, with_target=k, tts=0.5), row("paper", measured=False, hits=k, with_target=k),
                row("heuristic", hits=k - 1, with_target=k, tts=0.1),
                row("device", paradigm="quantum", hits=1, with_target=k, attempted=1)]

    def test_groups_sizes_status_and_rows(self):
        fam = instances.families(self.idx, self.summarize, lambda r: [r["family"], "all"])
        self.assertEqual(sorted(fam), ["a", "all", "b"])
        a = fam["a"]
        self.assertEqual((a["instances"], a["size"]), (2, [10, 30]))
        self.assertEqual(a["status"], {"best-known": 1, "optimal": 1})
        self.assertEqual(a["classical"]["method"], "exact")      # first measured classical row of the ranking
        self.assertEqual(a["reported"]["method"], "paper")       # first classical row not measured by QvsC
        self.assertEqual((a["classical_rows"], a["classical_all"]), (2, 1))
        self.assertEqual([q["method"] for q in a["quantum"]], ["device"])
        self.assertIsNone(a["proof"])
        self.assertEqual(fam["all"]["instances"], 3)

    def test_proofs_keep_the_fastest_and_each_solver(self):
        proofs = {"a1": {"B&R": 3.0, "CP-SAT": 0.5}, "a2": {"B&R": 10.0}}
        p = instances.families(self.idx, self.summarize, lambda r: [r["family"]], proofs=proofs)["a"]["proof"]
        self.assertEqual((p["proved"], p["median"], p["max"]), (2, 5.25, 10.0))   # fastest: 0.5 and 10
        self.assertEqual(p["solvers"]["B&R"], dict(proved=2, median=6.5, max=10.0))
        self.assertEqual(p["solvers"]["CP-SAT"], dict(proved=1, median=0.5, max=0.5))
        self.assertEqual(instances.families(self.idx, self.summarize, lambda r: [r["family"]],
                                            proofs={})["b"]["proof"]["proved"], 0)


class LeaderboardGroupsTest(unittest.TestCase):
    def test_mis_groups(self):
        g = lambda name, fam: mis.groups_of(dict(name=name, family=fam))  # noqa: E731
        self.assertEqual(g("ebadi22-L10-g61", "rydberg-udg"), ["rydberg-udg", "rydberg-udg/ebadi22"])
        self.assertEqual(g("evil-N200-p98-s3m25x8", "evil"), ["evil", "evil/s3m25"])
        self.assertEqual(g("evil-N108-p98-chv12x9", "evil"), ["evil", "evil/chv12"])
        self.assertEqual(g("evil-odd", "evil"), ["evil", "evil/other"])
        self.assertEqual(g("C125-9", "qoblib"), ["qoblib"])

    def test_mis_target_status(self):
        st = mis.target_status
        self.assertEqual(st(dict(status="optimal", bound_source=["construction"])), "optimum by construction")
        self.assertEqual(st(dict(status="optimal", bound_source=["qoblib"])), "optimum from QOBLIB")
        self.assertEqual(st(dict(status="optimal", bound_source=["2026-11-25_cpsat_qvsc-baselines"])),
                         "optimum proved by a QvsC exact run")
        self.assertEqual(st(dict(status="best-known", bound_source=[])), "best known")

    def test_mis_exact_proofs(self):
        idx = {"g": dict(best_known=5), "h": dict(best_known=7)}
        bnr = Submission("bnr", dict(method="B&R", exact=True), source="verified, re-run")
        bnr.runs = {"g": [dict(size=5, row=dict(status="optimal", total_time_s="2.0"))],
                    "h": [dict(size=7, row=dict(status="timeout", total_time_s="3600"))]}
        cp = Submission("cp", dict(method="CP-SAT", exact=True), source="verified, re-run")
        cp.runs = {"g": [dict(size=5, row=dict(upper_bound="5", total_time_s="0.1"))],
                   "h": [dict(size=7, row=dict(upper_bound="9", total_time_s="30"))]}
        heur = Submission("arw", dict(method="ARW"), source="verified, re-run")
        heur.runs = {"g": [dict(size=5, row=dict(upper_bound="5", total_time_s="0.01"))]}
        self.assertEqual(mis.exact_proofs([bnr, cp, heur], idx), {"g": {"B&R": 2.0, "CP-SAT": 0.1}})

    def test_maxcut_exact_proofs(self):
        s = maxcut.Submission("cp", dict(method="CP-SAT", exact=True), source="verified, re-run")
        s.runs = {"x": [dict(cut=10, row=dict(upper_bound="10", total_time_s="1.5"))],
                  "y": [dict(cut=10, row=dict(upper_bound="12", total_time_s="10"))]}
        self.assertEqual(maxcut.exact_proofs([s], {}), {"x": {"CP-SAT": 1.5}})

    def test_maxcut_target_status(self):
        st = maxcut.target_status
        self.assertEqual(st(dict(status="below-reference", reference_source="optimum known by construction (planted)")),
                         "optimum by construction (planted)")
        self.assertEqual(st(dict(status="below-reference", reference_source="Ma & Hao")),
                         "literature value, not reached here")


class ReportTest(unittest.TestCase):
    def test_seconds(self):
        self.assertEqual(report.seconds(None), "–")
        self.assertEqual(report.seconds(0), "< 0.001 s")
        self.assertEqual(report.seconds(2.5e-05), "0.000025 s")
        self.assertEqual(report.seconds(0.0095), "0.0095 s")
        self.assertEqual(report.seconds(17.132), "17.1 s")
        self.assertEqual(report.seconds(3413.89), "3,414 s")

    def test_proof_cell(self):
        p = dict(proved=2, median=5.25, max=10.0, solvers={"KaMIS branch-and-reduce (exact)": dict(proved=2, max=10.0),
                                                            "CP-SAT": dict(proved=1, max=0.5)})
        self.assertEqual(report.proof_cell(p, 3),
                         "2/3: median 5.25 s, max 10 s; KaMIS branch-and-reduce 2, max 10 s; CP-SAT 1, max 0.5 s")
        self.assertEqual(report.proof_cell(None, 3, "not applicable"), "not applicable")
        self.assertEqual(report.proof_cell(dict(proved=0), 3), "0/3")

    def test_quantum_cell(self):
        rows = [row("a", "quantum", hits=3, with_target=10, attempted=5),
                row("b", "quantum", hits=3, with_target=10, attempted=4),
                row("c", "quantum", hits=7, with_target=10, label="quantum (simulator)")]
        self.assertEqual(report.quantum_cell(rows), "2 quantum hardware, best 3/4; 1 simulated, best 7/10")
        self.assertEqual(report.quantum_cell([]), "none")

    def test_render_replaces_only_the_blocks(self):
        text = "intro\n<!-- BEGIN generated: x -->\nold\n<!-- END generated: x -->\nhand-written\n"
        out = report.render(text, {"x": ["new", "lines"]})
        self.assertEqual(out, "intro\n<!-- BEGIN generated: x -->\nnew\nlines\n<!-- END generated: x -->\nhand-written\n")
        self.assertEqual(report.render(out, {"x": ["new", "lines"]}), out)
        with self.assertRaises(SystemExit):
            report.render(text, {"y": []})

    def test_every_track_has_a_block_and_known_tags(self):
        doc = (ROOT / "INSTANCES.md").read_text(encoding="utf-8")
        tags = {t for t, *_ in report.CRITERIA}
        for name in ["criteria", *report.TRACKS]:
            self.assertIn(report.BEGIN.format(name), doc)
        for cfg in report.TRACKS.values():
            for key, label, why, ts in cfg["groups"]:
                self.assertTrue(set(ts) <= tags, key)


if __name__ == "__main__":
    unittest.main()
