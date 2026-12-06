import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import agent_skill_sync as ass


def config_multi(tmp, refs=True):
    config = {
        "targets": [
            {"name": "agen-a", "path": str(Path(tmp) / "a" / "custom-skills")},
            {"name": "agen-b", "path": str(Path(tmp) / "b" / "custom-skills")},
        ],
        "state_file": str(Path(tmp) / "state.json"),
        "sources": [
            {"repo": "contoh/repo", "branch": "main", "skills_path": "skills",
             "skills": ["satu"], "include_references": refs}
        ],
    }
    path = Path(tmp) / "skills.json"
    path.write_text(json.dumps(config), encoding="utf-8")
    return path


def commit_palsu(repo, branch):
    return "c" * 40


def fetcher_refs(url):
    if "/contents/" in url and url.split("?")[0].endswith("/references"):
        return json.dumps([
            {"name": "panduan.md", "type": "file"},
            {"name": "dalam", "type": "dir"},
        ]).encode()
    if "/contents/" in url and url.split("?")[0].endswith("/references/dalam"):
        return json.dumps([{"name": "detail.txt", "type": "file"}]).encode()
    if url.endswith("/SKILL.md"):
        return b"# skill satu\nisi\n"
    if url.endswith("/references/panduan.md"):
        return b"panduan contoh\n"
    if url.endswith("/references/dalam/detail.txt"):
        return b"detail contoh\n"
    raise Exception(f"HTTP Error 404: {url}")


class TestReferences(unittest.TestCase):
    def test_daftar_references_rekursif(self):
        hasil = ass.daftar_references("contoh/repo", "main", "skills", "satu", fetcher=fetcher_refs)
        self.assertEqual(hasil, ["dalam/detail.txt", "panduan.md"])

    def test_references_tidak_ada_bukan_error(self):
        def fetcher(url):
            raise Exception("HTTP Error 404: Not Found")
        self.assertEqual(
            ass.daftar_references("contoh/repo", "main", "skills", "satu", fetcher=fetcher), []
        )

    def test_nama_references_berbahaya_ditolak(self):
        def fetcher(url):
            return json.dumps([{"name": "..", "type": "file"}]).encode()
        with self.assertRaises(ass.SyncError):
            ass.daftar_references("contoh/repo", "main", "skills", "satu", fetcher=fetcher)

    def test_sync_ikut_menulis_references(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = ass.load_config(config_multi(tmp))
            state = {"version": 2, "targets": {}}
            laporan = ass.sync_all(config, state, fetcher=fetcher_refs, commit_fetcher=commit_palsu)
            for nama in ("a", "b"):
                akar = Path(tmp) / nama / "custom-skills" / "satu"
                self.assertTrue((akar / "SKILL.md").exists())
                self.assertEqual((akar / "references" / "panduan.md").read_bytes(), b"panduan contoh\n")
                self.assertEqual((akar / "references" / "dalam" / "detail.txt").read_bytes(), b"detail contoh\n")
            self.assertEqual(len(laporan), 2)
            self.assertEqual(laporan[0]["baru"], 3)


class TestMultiTargetDanDryRun(unittest.TestCase):
    def test_config_targets_dibaca(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = ass.load_config(config_multi(tmp))
            self.assertEqual([t["name"] for t in config["targets"]], ["agen-a", "agen-b"])

    def test_nama_tujuan_dobel_ditolak(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "skills.json"
            path.write_text(json.dumps({
                "targets": [{"name": "sama", "path": "a"}, {"name": "sama", "path": "b"}],
                "sources": [{"repo": "contoh/repo", "skills": ["satu"]}],
            }), encoding="utf-8")
            with self.assertRaises(ass.SyncError):
                ass.load_config(path)

    def test_dry_run_tidak_menulis_diff_benar(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = ass.load_config(config_multi(tmp))
            state = {"version": 2, "targets": {}}
            laporan = ass.sync_all(config, state, fetcher=fetcher_refs,
                                   commit_fetcher=commit_palsu, dry_run=True)
            self.assertFalse((Path(tmp) / "a").exists())
            self.assertEqual(state["targets"], {})
            self.assertTrue(all(d["keadaan"] == "baru" for d in laporan[0]["diff"]))

    def test_dry_run_deteksi_berubah_dan_sama(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = ass.load_config(config_multi(tmp))
            state = {"version": 2, "targets": {}}
            ass.sync_all(config, state, fetcher=fetcher_refs, commit_fetcher=commit_palsu)
            akar = Path(tmp) / "a" / "custom-skills" / "satu"
            (akar / "SKILL.md").write_bytes(b"versi lama\n")
            laporan = ass.sync(config, state, config["targets"][0]["path"],
                                fetcher=fetcher_refs, commit_fetcher=commit_palsu,
                                nama_tujuan="agen-a", dry_run=True)
            keadaan = {d["file"]: d["keadaan"] for d in laporan[0]["diff"]}
            self.assertEqual(keadaan["SKILL.md"], "berubah")
            self.assertEqual(keadaan["references/panduan.md"], "sama")
            self.assertEqual((akar / "SKILL.md").read_bytes(), b"versi lama\n")

    def test_state_per_tujuan_terpisah(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = ass.load_config(config_multi(tmp))
            state = {"version": 2, "targets": {}}
            ass.sync_all(config, state, fetcher=fetcher_refs, commit_fetcher=commit_palsu)
            for nama in ("agen-a", "agen-b"):
                tercatat = state["targets"][nama]["sources"]["contoh/repo"]
                self.assertEqual(tercatat["commit"], "c" * 40)
                self.assertIn("references/panduan.md", tercatat["skills"]["satu"]["files"])


class TestStatusDanStateLama(unittest.TestCase):
    def test_status_terpasang_lawan_terbaru(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = ass.load_config(config_multi(tmp))
            state = {"version": 2, "targets": {}}
            ass.sync_all(config, state, fetcher=fetcher_refs, commit_fetcher=commit_palsu)
            hasil = ass.status(config, state, commit_fetcher=lambda r, b: "d" * 40)
            self.assertEqual(len(hasil), 2)
            self.assertTrue(all(h["ada_update"] for h in hasil))
            self.assertEqual(hasil[0]["commit_terpasang"], "c" * 40)
            self.assertEqual(hasil[0]["jumlah_skill_terpasang"], 1)

    def test_state_v01_dimigrasi(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            path.write_text(json.dumps({"sources": {"contoh/repo": {"commit": "e" * 40}}}),
                            encoding="utf-8")
            state = ass.load_state(path)
            self.assertEqual(state["targets"]["default"]["sources"]["contoh/repo"]["commit"], "e" * 40)

    def test_cli_status_dan_dry_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = config_multi(tmp)
            kode = ass.main(["sync", "--config", str(path), "--dry-run"],
                            fetcher=fetcher_refs, commit_fetcher=commit_palsu)
            self.assertEqual(kode, 0)
            self.assertFalse((Path(tmp) / "state.json").exists())
            kode = ass.main(["sync", "--config", str(path)],
                            fetcher=fetcher_refs, commit_fetcher=commit_palsu)
            self.assertEqual(kode, 0)
            kode = ass.main(["status", "--config", str(path), "--json"],
                            commit_fetcher=commit_palsu)
            self.assertEqual(kode, 0)

    def test_hash_diff_cocok_isi(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = ass.load_config(config_multi(tmp))
            laporan = ass.sync_all(config, {"version": 2, "targets": {}},
                                   fetcher=fetcher_refs, commit_fetcher=commit_palsu, dry_run=True)
            diff = {d["file"]: d for d in laporan[0]["diff"]}
            self.assertEqual(diff["SKILL.md"]["sha256_baru"],
                             hashlib.sha256(b"# skill satu\nisi\n").hexdigest())


if __name__ == "__main__":
    unittest.main()
