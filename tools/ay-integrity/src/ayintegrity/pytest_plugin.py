"""
version: 5
path: tools/ay-integrity/src/ayintegrity/pytest_plugin.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-300, AYI-FUN-310, AYI-FUN-320, AYI-FUN-330, AYI-FUN-340, AYI-FUN-350,
              AYI-FUN-620
Description: pytest plugin (entry point `pytest11`). Always registers the `req` and level
             markers. When the project declares `[tool.ayintegrity]`, records per test its
             markers, outcome, duration and executed lines (one coverage.py dynamic context
             per test — on pytest-cov's instance when present, else on its own), and writes
             the test-run file at the end of the session.
             Browser tests (any test using a `page` fixture, e.g. pytest-playwright's): the
             autouse fixture `ayintegrity_browser` collects V8 precise coverage through CDP
             (Chromium) of the UI files, merged into the executed lines of the test, and
             validates every exchange with the application's origin against the committed
             OpenAPI document — a mismatch fails the test with R030. Chromium keeps the
             coverage of a document across navigations only with `CHROMIUM_ARGS`.
"""

import json
import tempfile
from collections import defaultdict
from collections.abc import Generator
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest

# The project modules are imported lazily, inside the hooks: the plugin is loaded (entry
# point) before pytest-cov starts measuring, and import-time lines would be missed.
if TYPE_CHECKING:
    from ayintegrity.core.config import Config
    from ayintegrity.core.testrun import FileCoverage

LEVELS = ("unit", "integration", "functional")
MARKERS = (
    "req(*criteria): acceptance criteria this test proves (ay-integrity)",
    "unit: level — one function or class, pure logic (ay-integrity)",
    "integration: level — the application in-process, fakes for heavy parts (ay-integrity)",
    "functional: level — a user scenario end to end (ay-integrity)",
    "static: the test inspects files and runs no product code; not judged by T030 (ay-integrity)",
)
_STATE = pytest.StashKey[tuple["Config", Any]]()
_BROWSER = pytest.StashKey["BrowserRun"]()
CHROMIUM_ARGS = ["--disable-features=RenderDocument"]  # keep coverage across navigations
JS_SUFFIXES = (".js", ".mjs")


def measured_roots(config: "Config") -> list[str]:
    """Paths whose Python files are measured: every component path, else the code paths.

    Requirements: AYI-FUN-320
    """
    roots = [p for component in config.components.values() for p in component["paths"]]
    return sorted(set(roots or list(config.trace["code_paths"])))


def _source_dirs(config: "Config") -> list[str]:
    dirs = set()
    for rel in measured_roots(config):
        path = config.root / rel
        dirs.add(str(path if path.is_dir() else path.parent))
    return sorted(dirs)


def _pytest_cov_measures(early_config: pytest.Config, args: list[str]) -> bool:
    """pytest-cov will start its own measurement (`--cov` given, `--no-cov` absent)."""
    sources = getattr(early_config.known_args_namespace, "cov_source", None)
    return bool(sources) and "--no-cov" not in [str(a) for a in args]


@pytest.hookimpl(hookwrapper=True)  # around every other implementation, conftests included
def pytest_load_initial_conftests(
    early_config: pytest.Config, args: list[str]
) -> Generator[None, None, None]:
    """Measure the project's code from before its conftests import it — on pytest-cov's
    instance when `--cov` is given (nothing of the tool is imported before pytest-cov
    starts), else on our own instance, started before the conftests are loaded.

    Requirements: AYI-FUN-320
    """
    if _pytest_cov_measures(early_config, args):
        yield
        _configure(early_config, own_coverage=False)
        return
    _configure(early_config, own_coverage=True)
    yield


def _configure(early_config: pytest.Config, *, own_coverage: bool) -> None:
    from ayintegrity.core.config import ConfigError, load_config

    try:
        config = load_config(early_config.rootpath)
    except ConfigError:
        return
    cov = None
    if own_coverage:
        import coverage

        cov = coverage.Coverage(
            data_file=None,
            branch=True,
            source=_source_dirs(config),
            concurrency=["thread"],
            config_file=False,
        )
        cov.start()
    early_config.stash[_STATE] = (config, cov)


def pytest_configure(config: pytest.Config) -> None:
    """Register the markers; start recording when the project is configured.

    Requirements: AYI-FUN-310, AYI-FUN-300
    """
    for line in MARKERS:
        config.addinivalue_line("markers", line)
    state = config.stash.get(_STATE, None)
    if state is not None:
        config.pluginmanager.register(Recorder(config, *state), "ayintegrity-recorder")


class BrowserRun:
    """What one browser test collects: the CDP session measuring coverage (None outside
    Chromium) and the exchanges with the application.

    Requirements: AYI-FUN-330, AYI-FUN-340
    """

    def __init__(self, page: Any, contract: Any) -> None:
        self.page = page
        self.contract = contract
        self.exchanges: list[Any] = []
        self.cdp: Any = None
        try:
            cdp = page.context.new_cdp_session(page)
            cdp.send("Profiler.enable")
            cdp.send("Debugger.enable")  # needed for block (not only function) ranges
            cdp.send("Debugger.setSkipAllPauses", {"skip": True})
            cdp.send("Profiler.startPreciseCoverage", {"callCount": True, "detailed": True})
            self.cdp = cdp
        except Exception:  # not Chromium: no JavaScript coverage
            self.cdp = None
        if contract is not None:
            page.on("response", self.on_response)

    def on_response(self, response: Any) -> None:
        """Record an exchange of the application's origin (body read now: it is gone after
        a navigation).

        Requirements: AYI-FUN-340
        """
        from urllib.parse import urlsplit

        from ayintegrity.contracts.runtime import Exchange

        request = response.request
        target = urlsplit(request.url)
        try:
            page = urlsplit(request.frame.url)
        except Exception:  # request of a worker: no frame
            return
        if (target.scheme, target.netloc) != (page.scheme, page.netloc):
            return  # another origin: the project's own checks report it (R002)
        response_type = response.headers.get("content-type", "")
        body = None
        if response_type.split(";")[0].strip().endswith("json"):
            try:
                body = response.body()
            except Exception:
                body = None
        self.exchanges.append(
            Exchange(
                method=request.method,
                path=target.path,
                status=response.status,
                request_type=request.headers.get("content-type", ""),
                request_body=request.post_data_buffer,
                response_type=response_type,
                response_body=body,
            )
        )

    def coverage(self) -> list[dict[str, Any]]:
        """Scripts measured since the start (empty outside Chromium).

        Requirements: AYI-FUN-330
        """
        if self.cdp is None:
            return []
        try:
            scripts: list[dict[str, Any]] = self.cdp.send("Profiler.takePreciseCoverage")["result"]
            self.cdp.send("Profiler.stopPreciseCoverage")
        except Exception:  # page already closed by the test
            return []
        return scripts


@pytest.fixture(autouse=True)
def ayintegrity_browser(request: pytest.FixtureRequest) -> Generator[None, None, None]:
    """For a test using a `page` fixture: JavaScript coverage of the UI files during the test
    and validation of its HTTP exchanges against the contract (R030).

    Requirements: AYI-FUN-330, AYI-FUN-340
    """
    recorder = request.config.pluginmanager.get_plugin("ayintegrity-recorder")
    if not isinstance(recorder, Recorder) or "page" not in request.fixturenames:
        yield
        return
    run = BrowserRun(request.getfixturevalue("page"), recorder.contract())
    request.node.stash[_BROWSER] = run
    yield
    recorder.add_js(request.node.nodeid, run.coverage())


class Recorder:
    """Collects markers, outcomes and per-test coverage; writes the test-run file.

    Requirements: AYI-FUN-300, AYI-FUN-320, AYI-FUN-350
    """

    def __init__(self, pytest_config: pytest.Config, config: "Config", own_cov: Any) -> None:
        self.pytest_config = pytest_config
        self.config = config
        self.own_cov = own_cov
        self.marks: dict[str, tuple[list[str], list[str], bool]] = {}
        self.phases: dict[str, list[tuple[str, str, bool]]] = defaultdict(list)
        self.durations: dict[str, float] = defaultdict(float)
        self.deselected = 0
        self.written: Path | None = None
        self.partial: list[str] = []
        self.js_tests: dict[str, dict[str, set[int]]] = {}
        self.js_files: dict[str, tuple[set[int], set[int]]] = {}  # code, covered
        self._contract: Any = False  # not loaded yet

    def contract(self) -> Any:
        """The committed OpenAPI contract (None when not configured).

        Requirements: AYI-FUN-340
        """
        if self._contract is False:
            from ayintegrity.contracts.runtime import load_contract

            name = self.config.contracts["openapi_file"]
            path = self.config.root / str(name or "")
            self._contract = load_contract(path) if name and path.is_file() else None
        return self._contract

    def ui_files(self) -> list[str]:
        """JavaScript files of the measured paths.

        Requirements: AYI-FUN-330
        """
        from ayintegrity.core.references import walk_files

        roots = measured_roots(self.config)
        return [rel for rel in walk_files(self.config, roots) if rel.endswith(JS_SUFFIXES)]

    def add_js(self, nodeid: str, scripts: list[dict[str, Any]]) -> None:
        """Map the V8 coverage of one test to lines of the UI files.

        Requirements: AYI-FUN-330
        """
        from ayintegrity.core.jscoverage import script_file, script_lines

        files = set(self.ui_files())
        executed = self.js_tests.setdefault(nodeid, {})
        for script in scripts:
            rel = script_file(str(script.get("url", "")), self.config.root, files)
            if rel is None:
                continue
            text = (self.config.root / rel).read_text(encoding="utf-8", errors="replace")
            lines = script_lines(text, script.get("functions", []))
            executed.setdefault(rel, set()).update(lines.covered)
            code, covered = self.js_files.setdefault(rel, (set(), set()))
            code.update(lines.code)
            covered.update(lines.covered)

    @pytest.hookimpl(wrapper=True)
    def pytest_runtest_call(self, item: pytest.Item) -> Generator[None, None, None]:
        """Fail a browser test whose exchanges do not match the contract (R030).

        Requirements: AYI-FUN-340
        """
        result = yield
        run = item.stash.get(_BROWSER, None)
        if run is not None and run.contract is not None:
            from ayintegrity.contracts.runtime import check_exchange

            messages = [m for e in run.exchanges for m in check_exchange(run.contract, e)]
            if messages:
                pytest.fail("\n".join(f"R030 {m}" for m in messages), pytrace=False)
        return result

    def _cov(self) -> Any:
        if self.own_cov is not None:
            return self.own_cov
        plugin = self.pytest_config.pluginmanager.getplugin("_cov")
        controller = getattr(plugin, "cov_controller", None)
        return getattr(controller, "cov", None)

    def _switch(self, context: str) -> None:
        cov = self._cov()
        if cov is not None:
            try:
                cov.switch_context(context)
            except Exception:  # coverage not started (e.g. pytest-cov --no-cov)
                return

    @pytest.hookimpl(trylast=True)
    def pytest_collection_modifyitems(self, items: list[pytest.Item]) -> None:
        """Level, criteria and `static` marker of each test.

        Requirements: AYI-FUN-310, AYI-FUN-620
        """
        for item in items:
            criteria = [str(a) for m in item.iter_markers("req") for a in m.args]
            levels = sorted({m.name for m in item.iter_markers() if m.name in LEVELS})
            static = item.get_closest_marker("static") is not None
            self.marks[item.nodeid] = (levels, criteria, static)

    def pytest_deselected(self, items: list[pytest.Item]) -> None:
        """Requirements: AYI-FUN-350"""
        self.deselected += len(items)

    @pytest.hookimpl(hookwrapper=True)
    def pytest_runtest_protocol(self, item: pytest.Item) -> Generator[None, None, None]:
        """One coverage context per test, threads included (flushed at each switch).

        Requirements: AYI-FUN-320
        """
        self._switch(item.nodeid)
        yield
        self._switch("")

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        """Requirements: AYI-FUN-350"""
        self.phases[report.nodeid].append(
            (str(report.when), str(report.outcome), hasattr(report, "wasxfail"))
        )
        self.durations[report.nodeid] += report.duration

    def _explicit_paths(self) -> bool:
        cfg = self.pytest_config
        if cfg.args_source != pytest.Config.ArgsSource.ARGS:
            return False
        given = {(cfg.invocation_params.dir / a.split("::")[0]).resolve() for a in cfg.args}
        defaults = {(cfg.rootpath / p).resolve() for p in cfg.getini("testpaths")} or {
            cfg.rootpath.resolve()
        }
        return given != defaults or any("::" in a for a in cfg.args)

    @pytest.hookimpl(trylast=True)
    def pytest_sessionfinish(self, session: pytest.Session) -> None:
        """Write the test-run file.

        Requirements: AYI-FUN-300, AYI-FUN-350
        """
        from ayintegrity.core.testrun import (
            TestResult,
            TestRun,
            outcome_of,
            partial_reasons,
            write_testrun,
        )

        if self.own_cov is not None:
            self.own_cov.stop()
        option = self.pytest_config.option
        ran = [nodeid for nodeid in self.marks if nodeid in self.phases]
        self.partial = partial_reasons(
            keyword=str(getattr(option, "keyword", "") or ""),
            markexpr=str(getattr(option, "markexpr", "") or ""),
            deselected=self.deselected,
            explicit_paths=self._explicit_paths(),
            last_failed=bool(getattr(option, "lf", False)),
            collected=len(self.marks),
            ran=len(ran),
        )
        lines_by_test, files = self._coverage()
        files = self._merge_js(lines_by_test, files)
        tests = [
            TestResult(
                nodeid=nodeid,
                levels=self.marks[nodeid][0],
                criteria=self.marks[nodeid][1],
                outcome=outcome_of(self.phases[nodeid]),
                duration=round(self.durations[nodeid], 4),
                lines=lines_by_test.get(nodeid, {}),
                static=self.marks[nodeid][2],
            )
            for nodeid in ran
        ]
        self.written = write_testrun(self.config, TestRun(self.partial, tests, files))

    def _rel(self, filename: str) -> str | None:
        path = Path(filename)
        if not path.is_absolute():
            path = Path.cwd() / path
        try:
            return path.resolve().relative_to(self.config.root.resolve()).as_posix()
        except ValueError:
            return None

    def _coverage(self) -> tuple[dict[str, dict[str, list[int]]], dict[str, "FileCoverage"]]:
        from ayintegrity.core.references import walk_files
        from ayintegrity.core.testrun import FileCoverage

        cov = self._cov()
        if cov is None:
            return {}, {}
        measured = {
            rel
            for rel in walk_files(self.config, measured_roots(self.config))
            if rel.endswith(".py")
        }
        data = cov.get_data()
        per_test: dict[str, dict[str, set[int]]] = defaultdict(lambda: defaultdict(set))
        for filename in data.measured_files():
            rel = self._rel(filename)
            if rel not in measured:
                continue
            for line, contexts in data.contexts_by_lineno(filename).items():
                for context in contexts:
                    if context:
                        per_test[context][rel].add(line)
        lines = {
            test: {rel: sorted(found) for rel, found in sorted(files.items())}
            for test, files in per_test.items()
        }
        from coverage.exceptions import NoDataError

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "coverage.json"
            try:
                cov.json_report(outfile=str(out))
                report = json.loads(out.read_text(encoding="utf-8"))
            except NoDataError:  # no Python file measured (e.g. a JavaScript-only project)
                report = {}
        files: dict[str, FileCoverage] = {}
        for filename, entry in report.get("files", {}).items():
            rel = self._rel(filename)
            if rel not in measured:
                continue
            summary = entry["summary"]
            files[rel] = FileCoverage(
                statements=summary["num_statements"],
                covered_lines=summary["covered_lines"],
                branches=summary.get("num_branches", 0),
                covered_branches=summary.get("covered_branches", 0),
                missing=sorted(entry.get("missing_lines", [])),
            )
        return lines, dict(sorted(files.items()))

    def _merge_js(
        self, lines: dict[str, dict[str, list[int]]], files: dict[str, "FileCoverage"]
    ) -> dict[str, "FileCoverage"]:
        """Add the JavaScript lines of browser tests; when a browser test ran, every UI file
        is measured (a file no test loaded is fully uncovered).

        Requirements: AYI-FUN-330
        """
        from ayintegrity.core.jscoverage import code_lines
        from ayintegrity.core.testrun import FileCoverage

        if not self.js_tests:
            return files
        for nodeid, executed in self.js_tests.items():
            merged = lines.setdefault(nodeid, {})
            for rel, found in executed.items():
                merged[rel] = sorted(set(merged.get(rel, [])) | found)
            lines[nodeid] = dict(sorted(merged.items()))
        for rel in self.ui_files():
            if rel in self.js_files:
                code, covered = self.js_files[rel]
            else:
                text = (self.config.root / rel).read_text(encoding="utf-8", errors="replace")
                code, covered = code_lines(text), set()
            files[rel] = FileCoverage(
                statements=len(code),
                covered_lines=len(covered & code),
                branches=0,
                covered_branches=0,
                missing=sorted(code - covered),
            )
        return dict(sorted(files.items()))

    def pytest_terminal_summary(self, terminalreporter: Any) -> None:
        """One line telling where the run was recorded.

        Requirements: AYI-FUN-300
        """
        from ayintegrity.core.testrun import TESTRUN_FILE

        if self.written is None:
            return
        partial = f" — partial run: {', '.join(self.partial)}" if self.partial else ""
        terminalreporter.write_line(f"ay-integrity: test run recorded in {TESTRUN_FILE}{partial}")
