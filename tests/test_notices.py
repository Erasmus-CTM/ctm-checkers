"""The ports of STACK's Maxima libraries carry the upstream copyright lines, name the ported files and the pin,
NOTICE lists every file that names STACK's copyright, and the modules derived from STACK's PHP and JSON files carry
the licence tag AGPL-3.0-or-later AND GPL-3.0-or-later while every other module carries AGPL-3.0-or-later
(NOTICE; no behaviour is tested here)."""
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
AGPL = "AGPL-3.0-or-later"
BOTH = "AGPL-3.0-or-later AND GPL-3.0-or-later"
# The modules that hold STACK's data or a port of its PHP code (NOTICE, section 2; decision of AC, 20 December 2026).
STACK_DERIVED = ["src/ctm_checkers/stack/" + name for name in (
    "stack_data.py", "stack_forbidden_data.py", "stack_protected_data.py", "stack_units_data.py",
    "qtest.py", "forbidden.py", "admission.js")]


def spdx(text):
    """The SPDX licence expressions a file states."""
    return [found.rstrip(".") for found in
            re.findall(r"SPDX-License-Identifier: ([\w.+-]+(?: (?:AND|OR|WITH) [\w.+-]+)*)", text)]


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
        assert spdx(text) == [AGPL], path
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


def test_the_modules_derived_from_stack_carry_both_licences_and_the_others_the_agpl():
    for path in STACK_DERIVED:
        text = (ROOT / path).read_text(encoding="utf-8")
        assert spdx(text[:400]) == [BOTH], path
        assert "the terms of both licences apply" in " ".join(text[:3000].lower().split()), path
    # Every module that names STACK's copyright is one of them, so a new module of STACK's data cannot be tagged AGPL alone.
    named = subprocess.check_output(["git", "-C", str(ROOT), "grep", "-l", "Copyright of STACK", "--", "src"], text=True).split()
    assert set(named) <= set(STACK_DERIVED), set(named) - set(STACK_DERIVED)
    # Files that are ctm-checkers' own keep the AGPL alone (the tag in a file's header, its first lines).
    files = subprocess.check_output(["git", "-C", str(ROOT), "ls-files", "--", "src", "tools", "tests"], text=True).split()
    tagged = 0
    for path in files:
        if path in STACK_DERIVED or not path.endswith((".py", ".js", ".cjs", ".mjs")):
            continue
        found = spdx((ROOT / path).read_text(encoding="utf-8")[:400])
        if found:
            tagged += 1
            assert found == [AGPL], (path, found)
    assert tagged >= 2


def test_notice_names_the_modules_that_carry_both_licences():
    notice = " ".join((ROOT / "NOTICE").read_text(encoding="utf-8").split())
    intro = notice[:notice.index("Upstream licence statements, as written")]
    assert BOTH in intro
    for path in STACK_DERIVED:
        assert Path(path).name in intro, path
        assert path in notice or Path(path).name in notice, path
    for needed in ("STACK wheel", "ctm-checkers-stack.js", "the terms of both licences apply"):
        assert needed in intro, needed
