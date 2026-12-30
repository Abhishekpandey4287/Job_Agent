"""Security regression tests for uploads / path hardening / TeX deny-list."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from job_platform.security_files import (
    assert_safe_filename,
    assert_safe_folder_name,
    assert_safe_tex_content,
    resolve_under,
)


def test_folder_rejects_traversal():
    with pytest.raises(ValueError):
        assert_safe_folder_name("../etc")
    with pytest.raises(ValueError):
        assert_safe_folder_name("1-../../passwd")
    with pytest.raises(ValueError):
        assert_safe_folder_name("a/b")


def test_folder_allows_priority_names():
    assert assert_safe_folder_name("1-Android") == "1-Android"
    assert assert_safe_folder_name("2-Backend") == "2-Backend"


def test_filename_strips_paths():
    assert assert_safe_filename("../../evil.tex") == "evil.tex"
    with pytest.raises(ValueError):
        assert_safe_filename("x\x00y.tex")


def test_tex_rejects_write18():
    with pytest.raises(ValueError):
        assert_safe_tex_content(b"\\write18{rm -rf /}")
    with pytest.raises(ValueError):
        assert_safe_tex_content(b"\\input{|/bin/sh}")
    assert_safe_tex_content(b"\\documentclass{article}\\begin{document}Hi\\end{document}")


def test_resolve_under_blocks_escape(tmp_path: Path):
    root = tmp_path / "profiles"
    root.mkdir()
    (root / "ok").mkdir()
    assert resolve_under(root, "ok").name == "ok"
    with pytest.raises(ValueError):
        resolve_under(root, "..", "outside")


def test_save_profile_file_rejects_evil_tex(tmp_path: Path, monkeypatch):
    from job_platform import reads

    profiles = tmp_path / "profiles"
    profiles.mkdir()
    (profiles / "9-Test").mkdir()
    monkeypatch.setattr(reads, "profiles_dir", lambda: profiles)
    with pytest.raises(ValueError):
        reads.save_profile_file("9-Test", "evil.tex", b"\\write18{id}")


def test_save_profile_json_roundtrip(tmp_path: Path, monkeypatch):
    from job_platform import reads

    profiles = tmp_path / "profiles"
    profiles.mkdir()
    (profiles / "9-Test").mkdir()
    monkeypatch.setattr(reads, "profiles_dir", lambda: profiles)
    payload = json.dumps({"name": "Abhishek", "skills": ["Java"]}).encode()
    path = reads.save_profile_file("9-Test", "master_resume.json", payload)
    assert Path(path).exists()
