"""
version: 5
path: tools/ay-integrity/src/ayintegrity/commands/check.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-400, AYI-FUN-430, AYI-FUN-440, AYI-FUN-450, AYI-FUN-700, AYI-TEC-160
Description: `ayintegrity check` — static coherence gates: generated contracts up to date
             (R011) when contracts are configured, the API client against the contract and no
             HTTP call elsewhere (R001-R004) when `api_client` is configured, UI types (R010)
             when a component has `typecheck_js`, imports following the declared layers (R020)
             when layers are configured.
"""

from ayintegrity.architecture.layers import check_layers
from ayintegrity.commands.contracts import contracts_configured, run_contracts
from ayintegrity.contracts.client import check_client, client_configured
from ayintegrity.contracts.typecheck import check_types, typecheck_configured
from ayintegrity.core.config import Config
from ayintegrity.core.findings import Finding, apply_severities


def run_check(config: Config) -> list[Finding]:
    """Findings of every configured static gate.

    Requirements: AYI-FUN-400, AYI-FUN-430, AYI-FUN-440, AYI-FUN-450, AYI-FUN-700, AYI-TEC-160
    """
    findings: list[Finding] = []
    if contracts_configured(config):
        findings += run_contracts(config, check=True).findings
    if client_configured(config):
        findings += check_client(config)
    if typecheck_configured(config):
        findings += check_types(config)
    findings += check_layers(config)
    return apply_severities(findings, config.rules)
