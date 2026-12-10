"""
version: 2
path: tools/ay-integrity/tests/unit/test_links.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-200, AYI-FUN-220, AYI-FUN-230, AYI-FUN-240, AYI-TEC-230, AYI-FUN-280
Description: requirement ↔ code ↔ test links on the `basic` fixture with injected defects —
             T010, T011, T020, inheritance through descendants, verification methods,
             enforcement by status and priority.
"""

from pathlib import Path

import pytest
from tests.helpers import TEC_FILE, inject, write

from ayintegrity.core.config import load_config
from ayintegrity.core.requirements import load_requirements
from ayintegrity.trace.links import MISSING, PARTIAL, PAUSED, VERIFIED, Trace, build_trace

DEMO = "src/demo.py"
APP = "src/ui/app.js"
HTML = "src/ui/index.html"
TESTS = "tests/test_demo.py"


def _trace(project: Path) -> Trace:
    config = load_config(project)
    return build_trace(config, load_requirements(config)[0])


def _found(trace: Trace, code: str) -> list[str]:
    return [f"{f.path}:{f.line} {f.message}" for f in trace.findings if f.code == code]


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-200.1")
def test_clean_fixture_is_fully_traced(project: Path) -> None:
    trace = _trace(project)
    assert trace.findings == []
    assert {rid: trace.state(rid) for rid in trace.reqset.requirements} == {
        "XX-FUN-100": VERIFIED,
        "XX-FUN-110": VERIFIED,
        "XX-FUN-120": PAUSED,
        "XX-TEC-100": VERIFIED,
    }


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-230.1")
def test_code_of_a_descendant_implements_the_ancestor(project: Path) -> None:
    inject(project, DEMO, "requirements: XX-FUN-100", "requirements: XX-FUN-110")
    inject(project, HTML, "requirements: XX-FUN-100", "requirements: XX-FUN-110")
    trace = _trace(project)
    assert trace.code_by_req.get("XX-FUN-100") is None
    assert "src/demo.py::run" in trace.implementers("XX-FUN-100")
    assert _found(trace, "T010") == []


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-230.1")
def test_code_of_the_ancestor_does_not_implement_a_descendant(project: Path) -> None:
    inject(project, DEMO, "Requirements: XX-FUN-110", "Requirements: XX-FUN-100")
    inject(project, APP, "// requirements: XX-FUN-110", "// requirements: XX-FUN-100")
    inject(project, APP, "@requirements XX-FUN-110", "@requirements XX-FUN-100")
    trace = _trace(project)
    assert _found(trace, "T010") == [
        "requirements/functional/FUN-100-demo.md:13 XX-FUN-110 (should) is not implemented: "
        "no code references it or a descendant"
    ]
    assert trace.state("XX-FUN-110") == MISSING
    assert trace.criterion_state("XX-FUN-110.1") == MISSING


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-230.2")
@pytest.mark.parametrize("method", ["inspection", "analysis"])
def test_inspection_and_analysis_need_no_test(project: Path, method: str) -> None:
    inject(project, TEC_FILE, "**Verification**: test", f"**Verification**: {method}")
    inject(project, TESTS, '    @pytest.mark.req("XX-TEC-100.1")\n', "")
    trace = _trace(project)
    assert _found(trace, "T011") == []
    assert trace.state("XX-TEC-100") == VERIFIED
    assert trace.criterion_state("XX-TEC-100.1") == VERIFIED


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-230.2")
def test_criterion_without_test_is_t011(project: Path) -> None:
    inject(project, TESTS, '    @pytest.mark.req("XX-TEC-100.1")\n', "")
    trace = _trace(project)
    assert _found(trace, "T011") == [f"{TEC_FILE}:9 XX-TEC-100.1 has no test"]
    assert trace.state("XX-TEC-100") == PARTIAL
    assert trace.criterion_state("XX-TEC-100.1") == PARTIAL


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-230.3", "AYI-TEC-230.1")
@pytest.mark.parametrize(
    ("old", "new"),
    [("**Priority**: must", "**Priority**: could"), ("**Status**: approved", "**Status**: draft")],
)
def test_not_enforced_requirements_never_give_errors(project: Path, old: str, new: str) -> None:
    inject(project, TEC_FILE, old, new)
    inject(project, DEMO, "    Requirements: XX-TEC-100\n", "    Requirements: XX-FUN-110\n")
    inject(
        project,
        TESTS,
        '    @pytest.mark.req("XX-TEC-100.1")\n',
        '    @pytest.mark.req("XX-FUN-110.1")\n',
    )
    trace = _trace(project)
    assert trace.findings == []
    assert trace.state("XX-TEC-100") == PAUSED
    assert trace.criterion_state("XX-TEC-100.1") == PAUSED
    assert trace.raw_state("XX-TEC-100") == MISSING


@pytest.mark.unit
@pytest.mark.req("AYI-TEC-230.1")
def test_could_is_enforced_when_configured(project: Path) -> None:
    inject(project, TEC_FILE, "**Priority**: must", "**Priority**: could")
    inject(project, DEMO, "    Requirements: XX-TEC-100\n", "    Requirements: XX-FUN-110\n")
    inject(
        project,
        "pyproject.toml",
        'code_paths = ["src"]',
        'code_paths = ["src"]\nenforce_priorities = ["must", "should", "could"]',
    )
    assert _found(_trace(project), "T010") == [
        f"{TEC_FILE}:4 XX-TEC-100 (could) is not implemented: no code references it or a descendant"
    ]


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-240.1")
def test_orphan_files_and_public_units_are_t020(project: Path) -> None:
    write(project, "src/orphan.py", '"""No header."""\n\n\ndef api():\n    return 1\n')
    write(project, "src/ui/style.css", "body { margin: 0; }\n")
    write(project, "src/ui/util.js", "// requirements: XX-FUN-110\nexport function shown() {}\n")
    inject(project, DEMO, "    Requirements: XX-TEC-100\n", "")
    trace = _trace(project)
    assert _found(trace, "T020") == [
        "src/demo.py:22 public class Layers without requirement reference",
        "src/demo.py:27 public method Layers.check without requirement reference",
        "src/orphan.py:1 file without requirement reference",
        "src/orphan.py:4 public function api without requirement reference",
        "src/ui/style.css:1 file without requirement reference",
        "src/ui/util.js:2 public function shown without requirement reference",
    ]


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-240.2")
def test_private_helpers_inherit_the_file_references(project: Path) -> None:
    trace = _trace(project)
    private = {u.label: u.refs for u in trace.units if not u.public}
    assert private == {"src/demo.py::_helper": [], "src/ui/app.js::helper": []}
    assert _found(trace, "T020") == []


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-240.3")
def test_excluded_files_are_not_orphans_but_still_traced(project: Path) -> None:
    write(project, "src/pkg/__init__.py", '"""Package."""\n')
    write(project, "src/gen/contracts.js", "export function generated() {}\n")
    write(project, "src/gen/extra.js", "// requirements: XX-TEC-100\nexport function x() {}\n")
    write(project, "src/empty.py", "\n")
    inject(
        project,
        "pyproject.toml",
        'code_paths = ["src"]',
        'code_paths = ["src"]\nexclude = ["**/__init__.py", "src/gen/*.js"]',
    )
    trace = _trace(project)
    assert _found(trace, "T020") == []
    assert "src/gen/extra.js" in trace.code_by_req["XX-TEC-100"]


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-210.4")
def test_reference_errors_in_code_are_located(project: Path) -> None:
    inject(
        project,
        DEMO,
        "    Requirements: XX-TEC-100\n",
        "    Requirements: XX-TEC-100, XX-TEC-999\n",
    )
    inject(project, APP, "@requirements XX-FUN-110", "@requirements XX-FUN-110.1")
    inject(project, HTML, "requirements: XX-FUN-100 -->", "requirements: XX-FUN-120 -->")
    trace = _trace(project)
    assert _found(trace, "T001") == [
        "src/demo.py:22 unknown reference XX-TEC-999",
        "src/ui/app.js:10 XX-FUN-110.1 is a criterion: reference the requirement",
    ]
    assert _found(trace, "T002") == ["src/ui/index.html:1 reference to deprecated XX-FUN-120"]


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-220.2")
def test_reference_errors_in_tests_are_located(project: Path) -> None:
    inject(project, TESTS, '"XX-FUN-110.1", "XX-FUN-110.2"', '"XX-FUN-110", "XX-FUN-110.2"')
    write(
        project,
        "tests/test_dyn.py",
        'import pytest\nC = "x"\n\n\n@pytest.mark.req(C)\ndef test_d():\n    pass\n',
    )
    trace = _trace(project)
    assert _found(trace, "T001") == [
        "tests/test_demo.py:15 XX-FUN-110 is a requirement: name its criteria (XX-FUN-110.n)",
        "tests/test_dyn.py:5 req marker argument is not a string literal",
    ]
    assert [t.nodeid for t in trace.tests_by_criterion["XX-FUN-110.2"]] == [
        "tests/test_demo.py::test_answer"
    ]


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-210.1", "AYI-FUN-220.1")
def test_unparseable_files_are_reported(project: Path) -> None:
    write(project, "src/broken.py", "# requirements: XX-FUN-100\ndef f(:\n")
    write(project, "tests/test_broken.py", "def test_x(:\n")
    write(project, "tests/helpers_broken.py", "def f(:\n")  # not a test file
    trace = _trace(project)
    assert [f.code + " " + f.path for f in trace.findings] == [
        "T020 src/broken.py",
        "T041 tests/test_broken.py",
    ]


@pytest.mark.unit
@pytest.mark.req("AYI-FUN-280.1", "AYI-FUN-280.2")
def test_named_files_are_traced_and_unreadable_code_paths_are_t021(project: Path) -> None:
    write(project, ".dockerignore", "# version: 1\n# requirements: XX-TEC-100\n**\n!src/\n")
    write(project, "Makefile", "# requirements: XX-FUN-110\nall:\n\ttrue\n")
    write(project, "data/notes.txt", "nothing to read\n")
    inject(
        project,
        "pyproject.toml",
        'code_paths = ["src"]',
        'code_paths = ["src", ".dockerignore", "Makefile", "data", "missing"]',
    )
    trace = _trace(project)
    assert ".dockerignore" in trace.code_by_req["XX-TEC-100"]
    assert "Makefile" in trace.code_by_req["XX-FUN-110"]
    assert _found(trace, "T021") == [
        "data:1 code path data holds no file whose references can be read",
        "missing:1 code path missing holds no file whose references can be read",
    ]
    assert [f.severity for f in trace.findings if f.code == "T021"] == ["warning", "warning"]
    inject(
        project,
        "pyproject.toml",
        '"Makefile", "data", "missing"]',
        '"Makefile"]\nheader_files = []',
    )
    trace = _trace(project)
    assert "Makefile" not in trace.code_by_req.get("XX-FUN-110", [])
    assert _found(trace, "T021") == [
        ".dockerignore:1 code path .dockerignore holds no file whose references can be read",
        "Makefile:1 code path Makefile holds no file whose references can be read",
    ]
