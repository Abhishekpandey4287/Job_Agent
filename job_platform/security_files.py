"""Shared file/path hardening for worker uploads (untrusted input)."""

from __future__ import annotations

import re
from pathlib import Path

_DANGEROUS_TEX = re.compile(
    r"(?:\\write18\b|\\ShellEscape\b|\\input\s*\{\s*\|)|"
    r"(?:\\immediate\s*\{\s*\|)",
    re.IGNORECASE,
)


def assert_safe_folder_name(folder_name: str) -> str:
    name = (folder_name or "").strip()
    if not name or "\x00" in name or "/" in name or "\\" in name or ".." in name:
        raise ValueError("Invalid folder name")
    if name.startswith("."):
        raise ValueError("Invalid folder name")
    if not re.match(r"^(\d+[-_\s]+[\w.\- ]+|[\w.\-]+)$", name):
        raise ValueError("Invalid folder name; prefer N-Name (e.g. 3-Flutter)")
    return name


def assert_safe_filename(filename: str) -> str:
    raw = filename or "upload.bin"
    if "\x00" in raw:
        raise ValueError("Invalid filename")
    name = Path(raw).name
    if not name or name in (".", "..") or ".." in name:
        raise ValueError("Invalid filename")
    return name


def assert_safe_tex_content(data: bytes) -> None:
    text = data.decode("utf-8", errors="replace")
    if _DANGEROUS_TEX.search(text):
        raise ValueError("TeX contains disallowed shell/write constructs")


def resolve_under(root: Path, *parts: str) -> Path:
    root = root.resolve()
    candidate = root.joinpath(*parts).resolve()
    try:
        candidate.relative_to(root)
    except ValueError as e:
        raise ValueError("Path traversal blocked") from e
    return candidate
