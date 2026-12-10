"""
version: 3
path: tools/ay-integrity/tests/functional/test_cli.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-100, AYI-FUN-140, AYI-FUN-830, AYI-FUN-840, AYI-TEC-210
Description: command line end to end on a copy of the `basic` fixture — exit codes, finding
             format, JSON, summary, requirement subtree, configuration errors, docs.
"""

import json
import re
from pathlib import Path

import pytest
from tests.helpers import FUN_FILE, TEC_FILE, inject

from ayintegrity.cli import main
from ayintegrity.commands.docs import TOPICS

FINDING_LINE = r"^[RT]\d{3} (error|warning|info) \S+:\d+ .+$"


def run(capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, str, str]:
    code = main(list(args))
    out, err = capsys.readouterr()
    return code, out, err


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-100.1", "AYI-FUN-840.1")
def test_trace_on_clean_project_exits_0(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, out, err = run(capsys, "--root", str(project), "trace", "--format-only")
    assert (code, out) == (0, "")
    assert err.strip() == "0 error(s), 0 warning(s)"


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-100.1", "AYI-FUN-840.1", "AYI-FUN-840.2")
def test_trace_reports_each_injected_error_and_exits_1(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    inject(project, TEC_FILE, "`XX-FUN-110.1`", "`XX-FUN-990`")
    inject(project, TEC_FILE, "**Priority**: must", "**Priority**: high")
    inject(project, FUN_FILE, "### XX-FUN-120 — Old", "### XX-FUN-100 — Old")
    code, out, err = run(capsys, "--root", str(project), "trace", "--format-only")
    assert code == 1
    lines = out.splitlines()
    locations = [line.split()[2].rsplit(":", 1) for line in lines]
    assert locations == sorted(locations, key=lambda loc: (loc[0], int(loc[1])))
    assert any(
        line.startswith(f"T001 error {TEC_FILE}:7 unknown reference XX-FUN-990") for line in lines
    )
    assert any(
        line.startswith(f"T003 error {TEC_FILE}:6 XX-TEC-100: Priority 'high'") for line in lines
    )
    assert any(
        line.startswith(f"T003 error {FUN_FILE}:28 duplicate id XX-FUN-100") for line in lines
    )
    assert all(re.match(FINDING_LINE, line) for line in lines)
    assert err.strip() == f"{len(lines)} error(s), 0 warning(s)"


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-840.1", "AYI-FUN-130.2")
def test_warnings_alone_exit_0(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    inject(project, TEC_FILE, "`XX-FUN-110.1`", "`XX-FUN-120`")
    code, out, err = run(capsys, "--root", str(project), "trace")
    assert code == 0
    assert out == f"T002 warning {TEC_FILE}:7 reference to deprecated XX-FUN-120\n"
    assert err.strip() == "0 error(s), 1 warning(s)"


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-840.1", "AYI-TEC-220.2")
def test_severity_override_turns_warning_into_gate_error(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    inject(project, TEC_FILE, "`XX-FUN-110.1`", "`XX-FUN-120`")
    with (project / "pyproject.toml").open("a", encoding="utf-8") as handle:
        handle.write('\n[tool.ayintegrity.rules]\nT002 = "error"\n')
    code, out, _err = run(capsys, "--root", str(project), "trace")
    assert code == 1
    assert out.startswith("T002 error ")


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-840.2")
def test_json_output_has_the_same_findings(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    inject(project, TEC_FILE, "`XX-FUN-110.1`", "`XX-FUN-990`")
    _code, text, _err = run(capsys, "--root", str(project), "trace")
    code, out, _err = run(capsys, "--root", str(project), "trace", "--json")
    assert code == 1
    data = json.loads(out)
    assert [
        f"{d['code']} {d['severity']} {d['path']}:{d['line']} {d['message']}" for d in data
    ] == (text.splitlines())


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-140.1")
def test_summary_text_and_json(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, out, _err = run(capsys, "--root", str(project), "trace", "--summary")
    assert code == 0
    assert out.splitlines()[0] == "4 requirements, 4 criteria"
    assert "  type     FUN: 3, TEC: 1" in out.splitlines()
    code, out, _err = run(capsys, "--root", str(project), "trace", "--summary", "--json")
    data = json.loads(out[out.index("{") :])
    assert data["total"] == {"requirements": 4, "criteria": 4}
    assert json.loads(out[: out.index("{")] or "[]") == []


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-140.2")
def test_req_option_lists_the_subtree(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    args = ("--root", str(project), "trace", "--format-only")
    code, out, _err = run(capsys, *args, "--req", "XX-FUN-100")
    assert code == 0
    assert out.splitlines() == [
        "XX-FUN-100  Demo feature",
        "XX-FUN-110  Multi-line requirement",
        "XX-FUN-120  Old behaviour",
    ]
    _code, out, _err = run(capsys, *args, "--req", "XX-FUN-110", "--json")
    assert json.loads(out[out.index("{") :]) == {"req": "XX-FUN-110", "descendants": ["XX-FUN-110"]}
    _code, out, _err = run(capsys, *args, "--req", "XX-FUN-999")
    assert out.strip() == "unknown requirement XX-FUN-999"


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-260.1")
def test_req_option_lists_code_and_tests_of_the_subtree(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, out, _err = run(capsys, "--root", str(project), "trace", "--req", "XX-FUN-100")
    assert code == 0
    assert out.splitlines() == [
        "XX-FUN-100  Demo feature  ✅",
        "    code  src/demo.py",
        "    code  src/ui/index.html",
        "    test  XX-FUN-100.1  tests/test_end_to_end.py::test_demo_end_to_end",
        "XX-FUN-110  Multi-line requirement  ✅",
        "    code  src/demo.py::run",
        "    code  src/ui/app.js",
        "    code  src/ui/app.js::answer",
        "    test  XX-FUN-110.1  tests/test_demo.py::test_answer",
        "    test  XX-FUN-110.2  tests/test_demo.py::test_answer",
        "XX-FUN-120  Old behaviour  ⏸",
    ]
    _code, out, _err = run(capsys, "--root", str(project), "trace", "--req", "XX-TEC-100", "--json")
    assert json.loads(out[out.index("{") :]) == {
        "req": "XX-TEC-100",
        "descendants": ["XX-TEC-100"],
        "code": {"XX-TEC-100": ["src/demo.py::Layers"]},
        "tests": {"XX-TEC-100.1": ["tests/test_demo.py::TestLayers::test_layers"]},
    }


@pytest.mark.functional
@pytest.mark.req("AYI-TEC-210.1", "AYI-FUN-840.1")
def test_configuration_error_exits_2_with_key_path(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with (project / "pyproject.toml").open("a", encoding="utf-8") as handle:
        handle.write("\n[tool.ayintegrity.graph]\nformat = ['svg']\n")
    code, out, err = run(capsys, "--root", str(project), "trace")
    assert (code, out) == (2, "")
    assert "tool.ayintegrity.graph.format: unknown key" in err


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-840.1")
def test_missing_configuration_exits_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, _out, err = run(capsys, "--root", str(tmp_path), "trace")
    assert code == 2
    assert "no pyproject.toml with [tool.ayintegrity]" in err


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-840.1")
def test_usage_error_exits_2(capsys: pytest.CaptureFixture[str]) -> None:
    assert run(capsys, "frobnicate")[0] == 2
    assert run(capsys)[0] == 2


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-840.3")
def test_help_documents_every_command_and_option(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, _err = run(capsys, "--help")
    assert code == 0
    for word in ("--root", "--version", "trace", "docs"):
        assert word in out
    _code, out, _err = run(capsys, "trace", "--help")
    for option in ("--format-only", "--summary", "--req", "--json"):
        assert option in out
    _code, out, _err = run(capsys, "docs", "--help")
    assert "topic" in out and "item" in out
    code, out, _err = run(capsys, "--version")
    assert (code, out.strip()) == (0, "ayintegrity 0.1.0")


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-830.1")
def test_docs_lists_and_prints_every_topic(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, _err = run(capsys, "docs")
    assert (code, out.split()) == (0, list(TOPICS))
    assert TOPICS == (
        "approach", "requirements-format", "contracts-and-graph",
        "testing-strategy", "rules", "configuration", "adopting",
    )  # fmt: skip
    for topic in TOPICS:
        code, out, _err = run(capsys, "docs", topic)
        assert code == 0
        assert f"path: tools/ay-integrity/docs/{topic}.md" in out


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-830.2")
def test_docs_rule_entry_prints_only_that_rule(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, _err = run(capsys, "docs", "rules", "T030")
    assert code == 0
    lines = out.splitlines()
    assert lines[0].startswith("| Code |")
    assert len(lines) == 3 and lines[2].startswith("| `T030` | error | unproven trace")


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-830.2", "AYI-FUN-840.1")
@pytest.mark.parametrize("args", [("docs", "rules", "T999"), ("docs", "approach", "T030")])
def test_docs_unknown_rule_or_item_exits_2(
    capsys: pytest.CaptureFixture[str], args: tuple[str, ...]
) -> None:
    code, _out, err = run(capsys, *args)
    assert code == 2
    assert err.startswith("error: ")


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-840.1")
def test_docs_unknown_topic_is_a_usage_error(capsys: pytest.CaptureFixture[str]) -> None:
    assert run(capsys, "docs", "nope")[0] == 2
