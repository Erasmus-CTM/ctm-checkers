"""The ports of STACK's Maxima libraries carry the upstream copyright lines, name the ported files and the pin,
and NOTICE lists every file that names STACK's copyright (NOTICE; no behaviour is tested here)."""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PIN = "33383047af39c204bf4442802a058f8b918b2b1b"
PORTS = {
    "src/ctm_checkers/parsons/proof.py": ["Copyright (C) 2023 Chris Sangwin", "stack/maxima/proof.mac", "stack/maxima/contrib/prooflib.mac"],
    "src/ctm_checkers/parsons/match.py": ["Copyright (C) 2023 Chris Sangwin", "Copyright (C) 2024 Salvatore Mercuri",
                                          "stack/maxima/proof.mac", "stack/maxima/contrib/matchlib.mac"],
}


def header(path):
    """The comment lines before the module docstring, on one line."""
    lines = []
    for line in (ROOT / path).read_text(encoding="utf-8").splitlines():
        if not line.startswith("#"):
            break
        lines.append(line[1:].strip())
    return " ".join(" ".join(lines).split())


def test_ports_carry_upstream_notices_and_the_project_licence():
    for path, needles in PORTS.items():
        text = header(path)
        for needle in needles:
            assert needle in text, (path, needle)
        assert PIN in text, path
        assert "SPDX-License-Identifier: AGPL-3.0-or-later" in text, path
        assert "licensed AGPL-3.0-or-later" in text, path
        assert "GNU General Public License version two" in text, path


def test_notice_lists_the_ports_the_pin_and_every_file_that_names_stack_copyright():
    notice = " ".join((ROOT / "NOTICE").read_text(encoding="utf-8").split())
    assert PIN in notice
    for path in PORTS:
        assert path in notice, path
    for needle in ("Copyright (C) 2023 Chris Sangwin", "Copyright (C) 2024 Salvatore Mercuri", "version two"):
        assert needle in notice, needle
    files = subprocess.check_output(["git", "-C", str(ROOT), "grep", "-l", "Copyright of STACK", "--", "src"], text=True).split()
    assert files
    for path in files:
        assert path in notice or Path(path).name in notice, path
        if Path(path).name.startswith("stack_"):
            assert re.search(r"commit 33383047af39", (ROOT / path).read_text(encoding="utf-8")), path
