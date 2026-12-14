"""Error types shared by every stage of the interpreter.

Keeping one error hierarchy means the CLI can catch a single base class
(``MiniError``) while tests can still assert on the specific stage that
failed (lexing, parsing, or runtime).
"""


class MiniError(Exception):
    """Base class. ``line`` is 1-based when known, else ``None``."""

    def __init__(self, message: str, line: int | None = None):
        self.line = line
        prefix = f"line {line}: " if line is not None else ""
        super().__init__(prefix + message)


class LexError(MiniError):
    """Raised when the source text cannot be split into tokens."""


class ParseError(MiniError):
    """Raised when tokens do not form a grammatically valid program."""


class MiniRuntimeError(MiniError):
    """Raised while executing a syntactically valid program."""
