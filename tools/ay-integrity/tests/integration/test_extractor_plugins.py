"""
version: 1
path: tools/ay-integrity/tests/integration/test_extractor_plugins.py
project: AyFondation/ay-integrity
requirements: AYI-TEC-120
Description: an extractor installed by another distribution (entry point
             `ayintegrity.extractors`, here a fake distribution put on sys.path) is discovered,
             runs on its component's files, and its nodes appear in the graph.
"""

import json
from pathlib import Path

import pytest
from tests.helpers import inject, write

from ayintegrity.cli import main
from ayintegrity.extractors.registry import UnknownExtractor, available, load_extractor

PLUGIN = """\
from ayintegrity.extractors.base import Extraction, Node


class KeysExtractor:
    name = "yaml-keys"
    suffixes = (".yaml",)

    def extract(self, sources, options):
        result = Extraction()
        for rel, text in sorted(sources.items()):
            for number, line in enumerate(text.splitlines(), start=1):
                if line and not line.startswith((" ", "#")) and ":" in line:
                    key = line.split(":")[0]
                    result.nodes.append(Node(f"yaml_key:{rel}#{key}", "yaml_key", key, rel, number))
        return result
"""


@pytest.fixture
def installed_plugin(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    site = tmp_path / "site"
    write(site, "fake_keys.py", PLUGIN)
    write(site, "fake_keys-1.0.dist-info/METADATA", "Metadata-Version: 2.1\nName: fake-keys\n"
          "Version: 1.0\n")  # fmt: skip
    write(site, "fake_keys-1.0.dist-info/entry_points.txt",
          "[ayintegrity.extractors]\nyaml-keys = fake_keys:KeysExtractor\n")  # fmt: skip
    monkeypatch.syspath_prepend(str(site))


@pytest.mark.integration
@pytest.mark.req("AYI-TEC-120.1")
@pytest.mark.usefixtures("installed_plugin")
def test_installed_extractor_is_discovered_and_its_nodes_are_in_the_graph(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert "yaml-keys" in available()
    write(project, "config/settings.yaml", "# requirements: XX-FUN-110\nlanguage: fr\nmodel: x\n")
    inject(project, "pyproject.toml", 'code_paths = ["src"]', 'code_paths = ["src", "config"]')
    inject(
        project,
        "pyproject.toml",
        "[tool.ayintegrity.trace]\n",
        '[tool.ayintegrity.components.conf]\nextractors = ["yaml-keys"]\npaths = ["config"]\n\n'
        "[tool.ayintegrity.trace]\n",
    )
    assert main(["--root", str(project), "graph"]) == 0
    capsys.readouterr()
    graph = json.loads((project / "docs/graph/graph.json").read_text(encoding="utf-8"))
    ids = {n["id"] for n in graph["nodes"]}
    assert {"yaml_key:config/settings.yaml#language", "yaml_key:config/settings.yaml#model"} <= ids
    assert {
        "source": "file:config/settings.yaml",
        "kind": "implements",
        "target": "requirement:XX-FUN-110",
        "attrs": {},
    } in graph["edges"]
    assert "function:demo.run" in ids  # files outside the component: default extractors


@pytest.mark.integration
@pytest.mark.req("AYI-TEC-120.2")
def test_unknown_extractor_cannot_be_loaded() -> None:
    with pytest.raises(UnknownExtractor, match=r"unknown extractor 'nope' \(available: .*python"):
        load_extractor("nope")
