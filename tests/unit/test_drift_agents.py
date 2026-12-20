"""Tests for drift in the instruction files that coding agents read."""

from __future__ import annotations

import asyncio
import subprocess
from pathlib import Path

import pytest

from glowfin.config import Config
from glowfin.drift.findings import DriftFinding
from glowfin.drift.runner import DriftRun, OfflineState, detect_drift
from glowfin.storage.metadata import RepoRecord

INSTRUCTIONS = """\
# Working in this repository

Run `make lint` before every commit.
Run `make test` for the suite.
Call `process_orders()` to handle an order.
The helper lives in `src/app/other.py`.
"""

# Every kind of file that agents read, in the place they read it.
AGENT_FILES = [
    "AGENTS.md",
    "CLAUDE.md",
    "GEMINI.md",
    ".github/copilot-instructions.md",
    ".cursor/rules/style.mdc",
    ".windsurfrules",
    ".clinerules",
]


def _git(root: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", "-C", str(root), *args],
        check=True,
        capture_output=True,
    )


def _write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _project(root: Path, agent_files: list[str]) -> None:
    """A project whose agent files name a function, a Make target and a file that a later commit
    removes or moves."""
    _write(root, "Makefile", ".PHONY: test lint\ntest:\n\tpytest\nlint:\n\truff check .\n")
    _write(
        root,
        "src/app/legacy.py",
        "def process_orders():\n    return 1\n\ndef keep():\n    return 2\n",
    )
    _write(root, "src/app/other.py", "VALUE = 1\n")
    _write(root, "README.md", "# App\n\nSee the code.\n")
    for rel in agent_files:
        _write(root, rel, INSTRUCTIONS)
    _git(root, "init", "-q", ".")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "one")
    _write(root, "src/app/legacy.py", "def keep():\n    return 2\n")
    _write(root, "Makefile", ".PHONY: test\ntest:\n\tpytest\n")
    _git(root, "mv", "src/app/other.py", "src/app/moved.py")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "two")


def _drift(root: Path) -> DriftRun:
    record = RepoRecord(id="offline", name="repo", source=str(root))
    return asyncio.run(detect_drift(OfflineState(Config(), root), record, llm=None))


def _stale(run: DriftRun, doc_file: str) -> dict[str, DriftFinding]:
    return {
        f.subject or "": f for f in run.findings if f.doc_file == doc_file and f.status == "stale"
    }


@pytest.mark.parametrize(
    "agent_file",
    ["GEMINI.md", ".github/copilot-instructions.md", ".cursor/rules/style.mdc", ".windsurfrules"],
)
def test_a_well_known_file_named_in_an_agent_file_is_checked(
    tmp_path: Path, agent_file: str
) -> None:
    # In a doc for a project's users, `tox.ini` means the reader's own file and is left
    # alone. Agent files are about this repository, so it is checked there.
    _write(tmp_path, "tox.ini", "[tox]\n")
    _write(tmp_path, "README.md", "# App\n\nCopy your `tox.ini` over.\n")
    _write(tmp_path, agent_file, "Run the checks listed in `tox.ini`.\n")
    _git(tmp_path, "init", "-q", ".")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "one")
    _git(tmp_path, "rm", "-q", "tox.ini")
    _git(tmp_path, "commit", "-qm", "two")
    run = _drift(tmp_path)
    assert set(_stale(run, agent_file)) == {"tox.ini"}
    assert _stale(run, "README.md") == {}


@pytest.mark.parametrize("agent_file", AGENT_FILES)
def test_stale_references_are_found_in_every_kind_of_agent_file(
    tmp_path: Path, agent_file: str
) -> None:
    _project(tmp_path, [agent_file])
    run = _drift(tmp_path)
    assert agent_file in run.doc_files
    found = _stale(run, agent_file)
    assert set(found) == {"make lint", "process_orders()", "src/app/other.py"}
    assert all(f.doc_role == "agent" and f.confidence == "high" for f in found.values())
    assert found["src/app/other.py"].suggestion == "src/app/moved.py"


def test_a_name_kept_only_in_agent_files_still_counts_as_removed(tmp_path: Path) -> None:
    # The same stale lines sit in every agent file. If these files counted as code, each would
    # keep the names alive for the others and nothing would be reported.
    _project(tmp_path, AGENT_FILES)
    run = _drift(tmp_path)
    for agent_file in AGENT_FILES:
        assert {"make lint", "process_orders()"} <= set(_stale(run, agent_file)), agent_file


def test_up_to_date_instructions_are_left_alone(tmp_path: Path) -> None:
    _project(tmp_path, ["AGENTS.md"])
    _write(tmp_path, "AGENTS.md", "Run `make test`. Call `keep()`.\nSee `src/app/moved.py`.\n")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "refresh the instructions")
    assert [f for f in _drift(tmp_path).findings if f.status == "stale"] == []
