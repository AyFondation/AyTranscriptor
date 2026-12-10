"""
version: 1
path: tools/ay-integrity/src/ayintegrity/commands/docs.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-830
Description: `ayintegrity docs [topic] [rule]` — print shipped documents or one rule entry.
"""

from ayintegrity.resources import asset_dir

TOPICS = (
    "approach",
    "requirements-format",
    "contracts-and-graph",
    "testing-strategy",
    "rules",
    "configuration",
    "adopting",
)


class DocsError(Exception):
    """Unknown topic or rule (usage error).

    Requirements: AYI-FUN-830
    """


def run_docs(topic: str | None = None, item: str | None = None) -> str:
    """Topic list, a whole document, or one rule entry of `rules`.

    Requirements: AYI-FUN-830
    """
    if topic is None:
        return "\n".join(TOPICS)
    if topic not in TOPICS:
        raise DocsError(f"unknown topic {topic!r}; topics: {', '.join(TOPICS)}")
    text = asset_dir("docs").joinpath(f"{topic}.md").read_text(encoding="utf-8")
    if item is None:
        return text
    if topic != "rules":
        raise DocsError("an item can only be given for the 'rules' topic")
    rows = [line for line in text.splitlines() if line.startswith(f"| `{item}` ")]
    if not rows:
        raise DocsError(f"unknown rule {item!r}")
    header = next(line for line in text.splitlines() if line.startswith("| Code "))
    return "\n".join([header, "|---|---|---|---|", *rows])
