"""Command-line interface: run a ``.mini`` file, or start a REPL.

    python main.py examples/fibonacci.mini   # run a file
    python main.py                           # interactive REPL
    python main.py -e 'print(1 + 2);'        # one-liner

Exit codes: 0 = success, 1 = Mini lex/parse/runtime error,
2 = usage error (e.g. file not found).
"""

import argparse
import sys

from .errors import MiniError, MiniRuntimeError
from .interpreter import Interpreter, stringify
from .lexer import Lexer
from .parser import Parser
from . import ast_nodes as ast


def run_source(source: str, interpreter: Interpreter) -> None:
    """Full pipeline: lex -> parse -> interpret."""
    tokens = Lexer(source).tokenize()
    statements = Parser(tokens).parse()
    try:
        interpreter.interpret(statements)
    except RecursionError:
        raise MiniRuntimeError(
            "maximum recursion depth exceeded (infinite recursion?)") from None


def run_file(path: str) -> int:
    try:
        with open(path, encoding="utf-8") as fh:
            source = fh.read()
    except OSError as exc:
        print(f"error: cannot read '{path}': {exc.strerror}", file=sys.stderr)
        return 2
    try:
        run_source(source, Interpreter())
    except MiniError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


def _repl_line(source: str, interpreter: Interpreter) -> None:
    """Run one REPL entry.

    A bare expression (no trailing semicolon needed) echoes its value,
    which is what makes a REPL feel alive: typing ``1 + 2`` prints ``3``.
    """
    tokens = Lexer(source).tokenize()
    statements = Parser(tokens).parse()
    if len(statements) == 1 and isinstance(statements[0], ast.ExprStmt):
        value = interpreter.evaluate(statements[0].expression)
        if value is not None:
            print(stringify(value))
    else:
        interpreter.interpret(statements)


def run_repl() -> int:
    print("Mini REPL — type 'exit' or Ctrl-D to quit.")
    interpreter = Interpreter()  # one interpreter: state persists per line
    buffer = ""
    while True:
        try:
            prompt = "... " if buffer else "mini> "
            line = input(prompt)
        except EOFError:
            print()
            return 0
        except KeyboardInterrupt:
            print()
            buffer = ""
            continue
        if not buffer and line.strip() in ("exit", "quit"):
            return 0
        buffer = f"{buffer}\n{line}" if buffer else line
        # Keep reading while braces/parens are unbalanced (multi-line fn/if).
        if buffer.count("{") > buffer.count("}") or \
                buffer.count("(") > buffer.count(")"):
            continue
        source, buffer = buffer, ""
        if not source.strip():
            continue
        if not source.rstrip().endswith((";", "}")):
            source += ";"  # allow `1 + 2` without a semicolon in the REPL
        try:
            _repl_line(source, interpreter)
        except MiniError as exc:
            print(f"error: {exc}", file=sys.stderr)
        except RecursionError:
            print("error: maximum recursion depth exceeded", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="mini", description="Interpreter for the Mini language.")
    parser.add_argument("file", nargs="?", help=".mini file to run (omit for REPL)")
    parser.add_argument("-e", "--eval", metavar="CODE",
                        help="run a snippet of Mini code and exit")
    args = parser.parse_args(argv)

    if args.eval is not None:
        try:
            run_source(args.eval, Interpreter())
        except MiniError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        return 0
    if args.file:
        return run_file(args.file)
    return run_repl()


if __name__ == "__main__":
    raise SystemExit(main())
