"""
version: 1
path: tools/ay-integrity/src/ayintegrity/__main__.py
project: AyFondation/ay-integrity
requirements: AYI-FUN-840
Description: `python -m ayintegrity` entry point.
"""

import sys

from ayintegrity.cli import main

if __name__ == "__main__":
    sys.exit(main())
