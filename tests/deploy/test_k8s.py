"""
version: 1
path: tests/deploy/test_k8s.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-360, TR-TEC-480, TR-TEC-680
Description: the Kubernetes manifests (k8s/) — one replica recreated, a volume for data only,
             probes, non-root without privilege escalation, no application variable; every
             overlay rendered by `kubectl kustomize` (with and without the `offline` component,
             skipped when kubectl is absent); `make k8s-down` keeps the data, `make k8s-purge`
             removes everything.
"""

import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml

from app.server.config import REPO_ROOT

pytestmark = [pytest.mark.unit, pytest.mark.static]  # inspect files, run no product code

K8S = REPO_ROOT / "k8s"
OVERLAYS = sorted(p.parent.name for p in (K8S / "overlays").glob("*/kustomization.yaml"))


def _load(path: Path) -> Any:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _all_documents() -> list[Any]:
    return [
        document
        for path in sorted(K8S.rglob("*.yaml"))
        for document in yaml.safe_load_all(path.read_text(encoding="utf-8"))
        if document
    ]


@pytest.mark.req("TR-TEC-680.1")
def test_one_replica_recreated_with_a_volume_for_data_only() -> None:
    deployment = _load(K8S / "base" / "deployment.yaml")
    spec = deployment["spec"]
    assert spec["replicas"] == 1
    assert spec["strategy"]["type"] == "Recreate"
    claims = [
        v["persistentVolumeClaim"]["claimName"]
        for v in spec["template"]["spec"]["volumes"]
        if "persistentVolumeClaim" in v
    ]
    assert claims == ["transcripteur-data"]
    container = spec["template"]["spec"]["containers"][0]
    assert {m["mountPath"] for m in container["volumeMounts"]} == {"/data", "/srv/secrets"}
    declared = [
        d["metadata"]["name"] for d in _all_documents() if d.get("kind") == "PersistentVolumeClaim"
    ]
    assert declared == ["transcripteur-data"]


@pytest.mark.req("TR-TEC-680.1")
def test_probes_on_health_non_root_and_no_privilege_escalation() -> None:
    pod = _load(K8S / "base" / "deployment.yaml")["spec"]["template"]["spec"]
    container = pod["containers"][0]
    for probe in ("startupProbe", "readinessProbe", "livenessProbe"):
        assert container[probe]["httpGet"]["path"] == "/api/health"
    assert pod["securityContext"]["runAsNonRoot"] is True
    assert container["securityContext"]["allowPrivilegeEscalation"] is False


@pytest.mark.req("TR-TEC-360.1")
def test_manifests_set_no_other_application_variable() -> None:
    names = set(re.findall(r"TRANSCRIPTOR_\w+", yaml.safe_dump(_all_documents())))
    assert names <= {  # patches included; the variables the image itself sets (TR-TEC-360.1)
        "TRANSCRIPTOR_HOST",
        "TRANSCRIPTOR_PORT",
        "TRANSCRIPTOR_DATA_DIR",
        "TRANSCRIPTOR_MODELS_DIR",
        "TRANSCRIPTOR_OFFLINE",
    }


@pytest.mark.req("TR-TEC-680.2", "TR-TEC-480.1")
@pytest.mark.parametrize("offline", [False, True], ids=["plain", "offline"])
@pytest.mark.parametrize("overlay", OVERLAYS)
def test_every_overlay_renders(overlay: str, offline: bool, tmp_path: Path) -> None:
    kubectl = shutil.which("kubectl")
    if kubectl is None:
        pytest.skip("kubectl not installed (runs on the host)")
    target = K8S / "overlays" / overlay
    if offline:  # the overlay plus the optional component, as an overlay would enable it
        target = tmp_path / "with-offline"
        target.mkdir()
        (target / "kustomization.yaml").write_text(
            "apiVersion: kustomize.config.k8s.io/v1beta1\nkind: Kustomization\n"
            f"resources: [{K8S / 'overlays' / overlay}]\n"
            f"components: [{K8S / 'components' / 'offline'}]\n",
            encoding="utf-8",
        )
    rendered = subprocess.run(
        [kubectl, "kustomize", "--load-restrictor", "LoadRestrictionsNone", str(target)],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    kinds = {d["kind"] for d in yaml.safe_load_all(rendered.stdout) if d}
    assert {"Deployment", "Service", "PersistentVolumeClaim"} <= kinds
    assert ("NetworkPolicy" in kinds) is offline
    assert ("TRANSCRIPTOR_OFFLINE" in rendered.stdout) is offline


def _recipe(target: str) -> str:
    """The commands of a Makefile target (its tab-indented lines)."""
    lines = (REPO_ROOT / "Makefile").read_text(encoding="utf-8").split(f"\n{target}:", 1)[1]
    return "\n".join(line for line in lines.splitlines()[1:] if line.startswith("\t") or not line)


@pytest.mark.req("TR-TEC-680.3")
def test_k8s_down_keeps_the_data_and_purge_removes_everything() -> None:
    down = _recipe("k8s-down").split("\n\n")[0]
    assert "delete deployment,service transcripteur" in down
    assert " -k " not in down and "pvc" not in down and "namespace" not in down
    assert "kubectl delete -k k8s/overlays/$(OVERLAY)" in _recipe("k8s-purge")
