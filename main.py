#!/usr/bin/env python3
"""Entry point: `python main.py [file.mini]` — no file starts the REPL."""

from mini.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
