"""Check diagnostic argument handling and failure reporting, without a GPU.

These tests do not validate drivers, confinement, or hardware acceleration.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


SCRIPT = Path(__file__).with_name("gpu-smoke.sh")


class GPUProbeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        bundled_bin = self.root / "usr/bin"
        bundled_bin.mkdir(parents=True)
        shutil.copy2(shutil.which("timeout"), bundled_bin / "timeout")
        # Reproduce an unusable PATH timeout without requiring confinement.
        path_bin = self.root / "path-bin"
        path_bin.mkdir()
        forbidden_timeout = path_bin / "timeout"
        forbidden_timeout.write_text("#!/bin/sh\necho 'wrong timeout' >&2\nexit 126\n")
        forbidden_timeout.chmod(0o755)
        ffmpeg = self.root / "opt/silo-ffmpeg/bin/ffmpeg"
        ffmpeg.parent.mkdir(parents=True)
        ffmpeg.write_text('''#!/usr/bin/python3
import json, os, sys
with open(os.environ["PROBE_COMMAND_LOG"], "a") as f:
    f.write(json.dumps(sys.argv[1:]) + "\\n")
sys.exit(int(os.environ.get("PROBE_EXIT", "0")))
''')
        ffmpeg.chmod(0o755)
        self.log = self.root / "commands.jsonl"
        self.env = dict(os.environ, SNAP=str(self.root),
                        PATH=str(path_bin) + os.pathsep + os.environ["PATH"],
                        PROBE_COMMAND_LOG=str(self.log))

    def run_probe(self, *args):
        return subprocess.run(["bash", str(SCRIPT), *args], env=self.env,
                              text=True, capture_output=True, timeout=10)

    def test_inventory_never_encodes(self):
        result = self.run_probe()
        self.assertEqual(result.returncode, 0, result.stderr)
        commands = [json.loads(line) for line in self.log.read_text().splitlines()]
        self.assertEqual(len(commands), 4)
        for args in commands:
            self.assertNotIn("-i", args)
        self.assertNotIn("PASS:", result.stdout)

    def test_invalid_or_missing_device_never_invokes_ffmpeg(self):
        for args in [("vaapi",), ("qsv", "0"), ("nvenc", "/dev/dri/renderD128"),
                     ("nvenc", "-1"), ("vaapi", "/tmp/device"), ("unknown",)]:
            with self.subTest(args=args):
                result = self.run_probe(*args)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(self.log.exists())

    def test_failed_encode_is_reported_as_failure(self):
        self.env["PROBE_EXIT"] = "17"
        result = self.run_probe("--candidate-env", "nvenc", "1")
        self.assertEqual(result.returncode, 17, result.stderr)
        self.assertNotIn("PASS:", result.stdout)
        args = json.loads(self.log.read_text())
        self.assertIn("cuda=cu:1", args)
        self.assertEqual(args[args.index("-frames:v") + 1], "60")
        self.assertEqual(args[-3:], ["-f", "null", "-"])

    def test_encode_uses_bundled_timeout(self):
        result = self.run_probe("vaapi", "/dev/dri/renderD128")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("PASS: vaapi", result.stdout)
        args = json.loads(self.log.read_text())
        self.assertIn("h264_vaapi", args)

    def test_cpu_tonemap_exercises_silo_filter_without_gpu(self):
        result = self.run_probe("cpu-tonemap")
        self.assertEqual(result.returncode, 0, result.stderr)
        args = json.loads(self.log.read_text())
        self.assertIn("silo_tonemap=tonemap=bt2390:w=320:h=-2",
                      args[args.index("-vf") + 1])
        self.assertNotIn("-init_hw_device", args)
        self.assertIn("PASS: cpu-tonemap", result.stdout)


if __name__ == "__main__":
    unittest.main()
