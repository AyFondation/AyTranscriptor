"""
version: 1
path: tests/test_no_model_loaded.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-720
Description: the default test suite loads no model. The watch installed by tests/conftest.py
             fails any test that opens a model file; this test proves the watch sees one.
"""

from pathlib import Path

import pytest

from tests.conftest import MODEL_SUFFIXES, MODELS_OPENED

pytestmark = pytest.mark.unit


@pytest.mark.static
@pytest.mark.req("TR-TEC-720.2")
@pytest.mark.parametrize("suffix", MODEL_SUFFIXES)
def test_opening_a_model_file_is_seen(tmp_path: Path, suffix: str) -> None:
    model = tmp_path / f"model{suffix}"
    model.write_bytes(b"weights")
    assert [str(model)] == MODELS_OPENED
    MODELS_OPENED.clear()  # seen: this test itself must not fail
    model.read_bytes()
    assert [str(model)] == MODELS_OPENED
    MODELS_OPENED.clear()
