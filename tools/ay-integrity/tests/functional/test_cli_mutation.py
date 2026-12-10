"""
version: 2
path: tools/ay-integrity/tests/functional/test_cli_mutation.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-900
Description: `ayintegrity mutation` on the `basic` fixture with a weakly tested function —
             surviving mutants reported with file, line, mutation and requirements, grouped per
             requirement; exit code 0 unless `mutation.blocking`; nothing written in the
             project; the project's other files available to the tests (a web UI served by
             the code, files inspected by static tests); setup errors (no paths, a
             `[tool.mutmut]` section).
"""

from pathlib import Path

import pytest
from tests.helpers import inject

from ayintegrity.cli import main

pytest.importorskip("mutmut")

WEAK = '''

def double(value: int) -> int:
    """Twice the value.

    Requirements: XX-FUN-110
    """
    return value * 2
'''
WEAK_TEST = """

@pytest.mark.req("XX-FUN-110.1")
def test_double() -> None:
    assert double(0) == 0  # weak: any factor passes
"""


def mutation_project(project: Path, blocking: bool) -> Path:
    (project / "src/demo.py").write_text(
        (project / "src/demo.py").read_text(encoding="utf-8") + WEAK, encoding="utf-8"
    )
    tests = project / "tests/test_demo.py"
    tests.write_text(tests.read_text(encoding="utf-8") + WEAK_TEST, encoding="utf-8")
    inject(
        project,
        "tests/test_demo.py",
        "from demo import Layers, run",
        "from demo import Layers, double, run",
    )
    config = project / "pyproject.toml"
    config.write_text(
        config.read_text(encoding="utf-8")
        + '\n[tool.ayintegrity.mutation]\npaths = ["src/demo.py"]\n'
        + f"blocking = {str(blocking).lower()}\n",
        encoding="utf-8",
    )
    return project


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-900.1", "AYI-FUN-900.2")
@pytest.mark.parametrize(
    ("blocking", "code", "severity"), [(False, 0, "warning"), (True, 1, "error")]
)
def test_surviving_mutants_are_reported_per_requirement(
    project: Path, capsys: pytest.CaptureFixture[str], blocking: bool, code: int, severity: str
) -> None:
    root = mutation_project(project, blocking)
    before = sorted(p.relative_to(root).as_posix() for p in root.rglob("*"))
    assert main(["--root", str(root), "mutation"]) == code
    out = capsys.readouterr().out
    line = (root / "src/demo.py").read_text(encoding="utf-8").splitlines().index(
        "    return value * 2"
    ) + 1
    findings = [f for f in out.splitlines() if f.startswith("T060")]
    assert findings == [
        f"T060 {severity} src/demo.py:{line} survived mutant `demo.x_double__mutmut_1`: "
        "return value * 2 → return value / 2 (requirements: XX-FUN-110)",
        f"T060 {severity} src/demo.py:{line} survived mutant `demo.x_double__mutmut_2`: "
        "return value * 2 → return value * 3 (requirements: XX-FUN-110)",
    ]
    assert "XX-FUN-110: 2 surviving\n" in out
    assert sorted(p.relative_to(root).as_posix() for p in root.rglob("*")) == before


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-900.1")
def test_files_beside_the_mutated_ones_are_available_to_the_tests(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = mutation_project(project, blocking=False)
    (root / "src/page.html").write_text("<p>served by the code</p>", encoding="utf-8")
    (root / "conf").mkdir()
    (root / "conf/settings.txt").write_text("a project file outside the code", encoding="utf-8")
    tests = root / "tests/test_demo.py"
    tests.write_text(
        tests.read_text(encoding="utf-8")
        + """

@pytest.mark.req("XX-FUN-110.1")
def test_page() -> None:
    import demo
    from pathlib import Path
    page = Path(demo.__file__).parent / "page.html"
    assert page.read_text(encoding="utf-8").startswith("<p>")
    assert (page.parents[1] / "conf/settings.txt").is_file()
""",
        encoding="utf-8",
    )
    assert main(["--root", str(root), "mutation"]) == 0  # the unmutated run passes
    assert "XX-FUN-110: 2 surviving" in capsys.readouterr().out


@pytest.mark.functional
@pytest.mark.req("AYI-FUN-900.2")
def test_setup_errors(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--root", str(project), "mutation"]) == 2
    assert "mutation.paths: required" in capsys.readouterr().err
    config = project / "pyproject.toml"
    config.write_text(
        config.read_text(encoding="utf-8")
        + '\n[tool.ayintegrity.mutation]\npaths = ["src"]\n\n[tool.mutmut]\ndebug = true\n',
        encoding="utf-8",
    )
    assert main(["--root", str(project), "mutation"]) == 2
    assert "[tool.mutmut]: remove it" in capsys.readouterr().err
