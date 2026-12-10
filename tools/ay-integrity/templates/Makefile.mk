# ayintegrity-template: version: 1 | path: tools/ay-integrity/templates/Makefile.mk | project: AyFondation/ay-integrity

contracts:  ## regenerate the API contracts (openapi.json, contracts.js)
	ayintegrity contracts

check:  ## static gates: contracts up to date, layers
	ayintegrity check

trace:  ## requirements, code and test links; writes the traceability matrix
	ayintegrity trace

report:  ## relevance of the last test run (run pytest first)
	ayintegrity report

graph:  ## workflow graph (JSON, Mermaid views, system SVG)
	ayintegrity graph
