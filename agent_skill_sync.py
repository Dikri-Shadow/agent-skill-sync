"""Sinkron file SKILL.md agen dari repo GitHub.

Tool kecil tanpa dependensi: baca konfigurasi JSON, cek commit terbaru
tiap repo sumber, unduh SKILL.md dari raw GitHub ke folder tujuan,
verifikasi file tidak kosong, hitung hash sha256, simpan state versi.

Mode `check` hanya melaporkan ada update atau tidak, tanpa menulis
file apa pun.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

__version__ = "0.1.0"

SAFE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
REPO_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*$")
USER_AGENT = f"agent-skill-sync/{__version__}"


class SyncError(Exception):
    """Kesalahan konfigurasi atau sinkronisasi yang bisa dilaporkan."""


def _cek_nama_aman(nama, label):
    if not isinstance(nama, str) or not SAFE_NAME.match(nama) or ".." in nama:
        raise SyncError(f"{label} tidak aman atau tidak valid: {nama!r}")
    return nama


def load_config(path):
    """Baca dan validasi file konfigurasi JSON."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise SyncError(f"file konfigurasi tidak ditemukan: {path}")
    except json.JSONDecodeError as e:
        raise SyncError(f"konfigurasi bukan JSON valid: {e}")
    if not isinstance(data, dict):
        raise SyncError("konfigurasi harus berupa objek JSON")
    sources = data.get("sources")
    if not isinstance(sources, list) or not sources:
        raise SyncError("konfigurasi wajib punya 'sources' berupa daftar tidak kosong")

    bersih = []
    nama_skill_terlihat = set()
    for i, src in enumerate(sources):
        if not isinstance(src, dict):
            raise SyncError(f"sources[{i}] harus berupa objek")
        repo = src.get("repo", "")
        if not isinstance(repo, str) or not REPO_NAME.match(repo):
            raise SyncError(f"sources[{i}].repo harus format 'pemilik/nama': {repo!r}")
        branch = _cek_nama_aman(src.get("branch", "main"), f"sources[{i}].branch")
        skills_path = src.get("skills_path", "skills")
        if not isinstance(skills_path, str) or skills_path.startswith("/") or ".." in skills_path.split("/"):
            raise SyncError(f"sources[{i}].skills_path tidak valid: {skills_path!r}")
        skills = src.get("skills")
        if not isinstance(skills, list) or not skills:
            raise SyncError(f"sources[{i}].skills wajib daftar tidak kosong")
        for skill in skills:
            _cek_nama_aman(skill, f"sources[{i}].skills")
            if skill in nama_skill_terlihat:
                raise SyncError(f"nama skill dobel di konfigurasi: {skill}")
            nama_skill_terlihat.add(skill)
        bersih.append(
            {"repo": repo, "branch": branch, "skills_path": skills_path.strip("/"), "skills": list(skills)}
        )

    return {
        "target_dir": data.get("target_dir", "custom-skills"),
        "state_file": data.get("state_file", ".agent-skill-sync-state.json"),
        "sources": bersih,
    }


def raw_url(repo, branch, skills_path, skill):
    prefix = f"{skills_path}/" if skills_path else ""
    return f"https://raw.githubusercontent.com/{repo}/{branch}/{prefix}{skill}/SKILL.md"


def fetch_bytes(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def latest_commit(repo, branch, fetcher=fetch_bytes):
    """Ambil sha commit terbaru branch lewat API GitHub (tanpa token)."""
    url = f"https://api.github.com/repos/{repo}/commits/{branch}"
    try:
        data = json.loads(fetcher(url).decode("utf-8"))
    except Exception as e:
        raise SyncError(f"gagal cek commit terbaru {repo}@{branch}: {e}")
    sha = data.get("sha")
    if not sha:
        raise SyncError(f"respons GitHub untuk {repo}@{branch} tidak punya sha")
    return sha


def load_state(path):
    p = Path(path)
    if not p.exists():
        return {"sources": {}}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        raise SyncError(f"file state rusak, bukan JSON valid: {path}")
    if not isinstance(data, dict) or not isinstance(data.get("sources", {}), dict):
        raise SyncError(f"file state formatnya tidak dikenal: {path}")
    data.setdefault("sources", {})
    return data


def save_state(path, state):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(p.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=2, sort_keys=True)
            f.write("\n")
        os.replace(tmp, p)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def check(config, state, commit_fetcher=latest_commit):
    """Laporkan status update tiap sumber. Tidak menulis file apa pun."""
    hasil = []
    for src in config["sources"]:
        sha = commit_fetcher(src["repo"], src["branch"])
        tercatat = state["sources"].get(src["repo"], {}).get("commit")
        hasil.append(
            {
                "repo": src["repo"],
                "branch": src["branch"],
                "commit_terbaru": sha,
                "commit_tercatat": tercatat,
                "ada_update": tercatat != sha,
                "skills": src["skills"],
            }
        )
    return hasil


def sync(config, state, target_dir, fetcher=fetch_bytes, commit_fetcher=latest_commit):
    """Unduh semua SKILL.md, verifikasi, lalu perbarui state.

    State sumber hanya diperbarui kalo semua skill sumber itu berhasil.
    File ditulis atomik per skill, jadi file lama tidak rusak kalo
    unduhan gagal di tengah.
    """
    target = Path(target_dir)
    laporan = []
    for src in config["sources"]:
        sha = commit_fetcher(src["repo"], src["branch"])
        info_skill = {}
        for skill in src["skills"]:
            url = raw_url(src["repo"], src["branch"], src["skills_path"], skill)
            try:
                isi = fetcher(url)
            except Exception as e:
                raise SyncError(f"gagal unduh {skill} dari {url}: {e}")
            if not isi or not isi.strip():
                raise SyncError(f"file kosong dari {url}, tidak ditulis")
            tujuan = target / skill / "SKILL.md"
            tujuan.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=str(tujuan.parent), suffix=".tmp")
            try:
                with os.fdopen(fd, "wb") as f:
                    f.write(isi)
                os.replace(tmp, tujuan)
            except BaseException:
                if os.path.exists(tmp):
                    os.unlink(tmp)
                raise
            info_skill[skill] = {
                "sha256": hashlib.sha256(isi).hexdigest(),
                "bytes": len(isi),
            }
        state["sources"][src["repo"]] = {
            "branch": src["branch"],
            "commit": sha,
            "synced_at": datetime.now(timezone.utc).isoformat(),
            "skills": info_skill,
        }
        laporan.append(
            {
                "repo": src["repo"],
                "branch": src["branch"],
                "commit": sha,
                "skills": info_skill,
                "total_bytes": sum(v["bytes"] for v in info_skill.values()),
            }
        )
    return laporan


def main(argv=None, fetcher=fetch_bytes, commit_fetcher=latest_commit):
    parser = argparse.ArgumentParser(
        prog="agent-skill-sync",
        description="Sinkron file SKILL.md agen dari repo GitHub.",
    )
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="perintah", required=True)
    for nama, bantuan in (
        ("check", "cek ada update atau tidak, tanpa mengubah file"),
        ("sync", "unduh SKILL.md terbaru dan simpan state"),
    ):
        p = sub.add_parser(nama, help=bantuan)
        p.add_argument("--config", default="skills.json", help="file konfigurasi JSON")
        p.add_argument("--target", default=None, help="folder tujuan, menimpa target_dir konfigurasi")
        p.add_argument("--state", default=None, help="file state, menimpa state_file konfigurasi")
        p.add_argument("--json", action="store_true", help="keluaran JSON buat diolah skrip lain")
    args = parser.parse_args(argv)

    try:
        config = load_config(args.config)
        state_path = args.state or config["state_file"]
        state = load_state(state_path)
        if args.perintah == "check":
            hasil = check(config, state, commit_fetcher=commit_fetcher)
            if args.json:
                print(json.dumps(hasil, indent=2))
            else:
                for h in hasil:
                    status = "ada update" if h["ada_update"] else "sudah terbaru"
                    print(f"{h['repo']}@{h['branch']}: {status} ({h['commit_terbaru'][:12]})")
            return 1 if any(h["ada_update"] for h in hasil) else 0
        target = args.target or config["target_dir"]
        laporan = sync(config, state, target, fetcher=fetcher, commit_fetcher=commit_fetcher)
        save_state(state_path, state)
        if args.json:
            print(json.dumps(laporan, indent=2))
        else:
            for lap in laporan:
                print(
                    f"{lap['repo']}@{lap['branch']}: {len(lap['skills'])} skill, "
                    f"{lap['total_bytes']} byte, commit {lap['commit'][:12]}"
                )
        return 0
    except SyncError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
