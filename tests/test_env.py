"""qvsc.env: the environment.json written by every run from Phase B on."""

import json
import tempfile
import unittest
from pathlib import Path

from qvsc import env

LSCPU = """Architecture:                            x86_64
CPU(s):                                  4
Vendor ID:                               AuthenticAMD
Model name:                              AMD EPYC 7763 64-Core Processor
Thread(s) per core:                      2
Core(s) per socket:                      2
Socket(s):                               1
CPU max MHz:                             3529.0520
Flags:                                   fpu sse2 avx avx2 fma
Hypervisor vendor:                       Microsoft
L1d cache:                               64 KiB (2 instances)
L3 cache:                                32 MiB (1 instance)
"""


class TestEnv(unittest.TestCase):
    def test_parse_lscpu(self):
        c = env.parse_lscpu(LSCPU)
        self.assertEqual(c["model"], "AMD EPYC 7763 64-Core Processor")
        self.assertEqual(c["logical_cpus"], 4)
        self.assertEqual(c["physical_cores"], 2)
        self.assertEqual(c["threads_per_core"], 2)
        self.assertAlmostEqual(c["mhz_max"], 3529.052)
        self.assertEqual(c["flags_avx"], ["avx", "avx2"])
        self.assertEqual(c["cache"], {"L1d": "64 KiB (2 instances)", "L3": "32 MiB (1 instance)"})
        self.assertEqual(c["hypervisor"], "Microsoft")

    def test_parse_lscpu_missing_fields_are_none(self):
        c = env.parse_lscpu("Model name: Some CPU\n")
        self.assertEqual(c["model"], "Some CPU")
        self.assertIsNone(c["physical_cores"])
        self.assertIsNone(c["cache"])
        self.assertIsNone(c["flags_avx"])

    def test_snapshot_round_trip_and_check(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "environment.json"
            self.assertEqual(env.main(["--out", str(out), "--job", "test-job"]), 0)
            data = json.loads(out.read_text())
        self.assertEqual(data["schema"], env.SCHEMA)
        self.assertEqual(data["job"], "test-job")
        self.assertTrue(data["cpu"]["model"])
        self.assertEqual(env.check(data), [])

    def test_check_reports_missing_fields(self):
        err = env.check({"schema": 99, "cpu": {}})
        self.assertTrue(any("unknown schema" in e for e in err))
        self.assertTrue(any("cpu.model" in e for e in err))
        self.assertTrue(any("'memory_gb'" in e for e in err))

    def test_check_rejects_non_objects(self):
        self.assertEqual(env.check([1, 2]), ["environment.json: not a JSON object"])
        self.assertEqual(env.check("text"), ["environment.json: not a JSON object"])

    def test_check_environment_reports_every_error(self):
        from qvsc import protocol
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            (folder / "environment").mkdir()
            (folder / "environment" / "a.json").write_text("[1]")
            (folder / "environment" / "b.json").write_text("{not json")
            (folder / "results.csv").write_text("instance,env\nx,a.json\ny,missing.json\n")
            err = protocol.check_environment(folder)
        self.assertTrue(any("a.json" in e and "not a JSON object" in e for e in err))
        self.assertTrue(any("b.json" in e and "not valid JSON" in e for e in err))
        self.assertTrue(any("missing.json" in e for e in err))

    def test_submission_without_environment_is_unaffected(self):
        from qvsc import protocol
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "results.csv").write_text("instance,seed\nx,1\n")
            self.assertEqual(protocol.check_environment(Path(d)), [])


if __name__ == "__main__":
    unittest.main()
