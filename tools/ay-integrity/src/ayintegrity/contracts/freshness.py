"""
version: 1
path: tools/ay-integrity/src/ayintegrity/contracts/freshness.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-430
Description: committed generated file versus a fresh generation — the first differing line.
"""


def first_difference(committed: str | None, fresh: str) -> tuple[int, str] | None:
    """(line number, fresh line) of the first difference; None when identical.

    Requirements: AYI-FUN-430
    """
    if committed == fresh:
        return None
    if committed is None:
        return 1, "file missing"
    old, new = committed.splitlines(), fresh.splitlines()
    for number, (a, b) in enumerate(zip(old, new, strict=False), start=1):
        if a != b:
            return number, b.strip()
    number = min(len(old), len(new)) + 1
    return number, (new[number - 1].strip() if number <= len(new) else "extra lines")
