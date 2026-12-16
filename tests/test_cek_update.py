"""Contoh pantau cron: diam kalo terbaru, bersuara kalo update/error."""
import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "examples" / "cek-update.sh"


def jalankan(kode_stub, pesan="laporan stub"):
    with tempfile.TemporaryDirectory() as tmp:
        stub = Path(tmp) / "python-stub"
        stub.write_text(
            "#!/bin/sh\nprintf '%s\\n' \"" + pesan + "\"\nexit "
            + str(kode_stub) + "\n", encoding="utf-8")
        stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
        env = dict(os.environ, PYTHON_BIN=str(stub))
        return subprocess.run(
            ["sh", str(SCRIPT), str(Path(tmp) / "skills.json")],
            capture_output=True, text=True, env=env)


class TestCekUpdate(unittest.TestCase):
    def test_terbaru_diam_kode_0(self):
        hasil = jalankan(0)
        self.assertEqual(hasil.returncode, 0)
        self.assertEqual(hasil.stdout, "")
        self.assertEqual(hasil.stderr, "")

    def test_ada_update_dicetak_kode_1(self):
        hasil = jalankan(1, "ada update abc123")
        self.assertEqual(hasil.returncode, 1)
        self.assertIn("ada update abc123", hasil.stdout)

    def test_error_ke_stderr_kode_2(self):
        hasil = jalankan(2, "config tidak ketemu")
        self.assertEqual(hasil.returncode, 2)
        self.assertIn("gagal cek update", hasil.stderr)
        self.assertIn("config tidak ketemu", hasil.stderr)


if __name__ == "__main__":
    unittest.main()
