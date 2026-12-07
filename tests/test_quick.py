"""Mode cepat: satu perintah tanpa file konfigurasi."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import agent_skill_sync as ass


def commit_palsu(repo, branch):
    return "c" * 40


def fetcher_palsu(url):
    if "/contents/" in url:
        return json.dumps([]).encode()
    return b"# skill\nisi\n"


class TestModeCepat(unittest.TestCase):
    def test_check_tanpa_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            kode = ass.main(
                ["check", "--repo", "obra/superpowers",
                 "--skill", "brainstorming",
                 "--state", str(Path(tmp) / "state.json")],
                commit_fetcher=commit_palsu)
            # belum pernah sync, jadi ada update
            self.assertEqual(kode, 1)

    def test_sync_tanpa_config_ke_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            tujuan = Path(tmp) / "custom-skills"
            kode = ass.main(
                ["sync", "--repo", "obra/superpowers",
                 "--skill", "brainstorming", "--skill", "writing-plans",
                 "--target", str(tujuan),
                 "--state", str(Path(tmp) / "state.json")],
                fetcher=fetcher_palsu, commit_fetcher=commit_palsu)
            self.assertEqual(kode, 0)
            self.assertTrue((tujuan / "brainstorming" / "SKILL.md").exists())
            self.assertTrue((tujuan / "writing-plans" / "SKILL.md").exists())

    def test_repo_tidak_valid_ditolak(self):
        kode = ass.main(["check", "--repo", "bukan-format",
                         "--skill", "satu"], commit_fetcher=commit_palsu)
        self.assertEqual(kode, 2)

    def test_skill_tidak_aman_ditolak(self):
        kode = ass.main(["check", "--repo", "obra/superpowers",
                         "--skill", "../jahat"], commit_fetcher=commit_palsu)
        self.assertEqual(kode, 2)

    def test_repo_tanpa_skill_ditolak(self):
        kode = ass.main(["check", "--repo", "obra/superpowers"],
                        commit_fetcher=commit_palsu)
        self.assertEqual(kode, 2)


class TestTokenEnv(unittest.TestCase):
    def test_header_token_dari_env(self):
        import os
        from unittest import mock
        with mock.patch.dict(os.environ, {"GITHUB_TOKEN": "rahasia-uji"}):
            self.assertEqual(ass._header_auth(),
                             {"Authorization": "Bearer rahasia-uji"})
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(ass._header_auth(), {})


if __name__ == "__main__":
    unittest.main()
