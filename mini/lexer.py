"""Lexer (tokenizer) for the Mini language.

The lexer is the first stage of the pipeline:

    source text --[lexer]--> tokens --[parser]--> AST --[interpreter]--> output

It scans the source character by character and groups characters into
*tokens*: numbers, strings, identifiers, keywords, operators and
punctuation. Whitespace and ``#`` comments are discarded, but newlines are
counted so every token knows which line it came from (used in error
messages).
"""

from dataclasses import dataclass
from enum import Enum, auto

from .errors import LexError


class TokenType(Enum):
    NUMBER = auto()
    STRING = auto()
    IDENT = auto()
    # Keywords
    LET = auto()
    IF = auto()
    ELSE = auto()
    WHILE = auto()
    FN = auto()
    RETURN = auto()
    TRUE = auto()
    FALSE = auto()
    # Operators / punctuation
    PLUS = auto()
    MINUS = auto()
    STAR = auto()
    SLASH = auto()
    PERCENT = auto()
    EQ = auto()        # =
    EQEQ = auto()      # ==
    BANG = auto()      # !
    BANGEQ = auto()    # !=
    LT = auto()
    LTE = auto()
    GT = auto()
    GTE = auto()
    AND = auto()       # &&
    OR = auto()        # ||
    LPAREN = auto()
    RPAREN = auto()
    LBRACE = auto()
    RBRACE = auto()
    COMMA = auto()
    SEMICOLON = auto()
    EOF = auto()


KEYWORDS = {
    "let": TokenType.LET,
    "if": TokenType.IF,
    "else": TokenType.ELSE,
    "while": TokenType.WHILE,
    "fn": TokenType.FN,
    "return": TokenType.RETURN,
    "true": TokenType.TRUE,
    "false": TokenType.FALSE,
}

_SINGLE_CHAR = {
    "+": TokenType.PLUS,
    "-": TokenType.MINUS,
    "*": TokenType.STAR,
    "/": TokenType.SLASH,
    "%": TokenType.PERCENT,
    "(": TokenType.LPAREN,
    ")": TokenType.RPAREN,
    "{": TokenType.LBRACE,
    "}": TokenType.RBRACE,
    ",": TokenType.COMMA,
    ";": TokenType.SEMICOLON,
}


@dataclass(frozen=True)
class Token:
    type: TokenType
    lexeme: str          # exact source text, e.g. "42" or "let"
    literal: object      # parsed value for NUMBER/STRING, else None
    line: int

    def __repr__(self) -> str:  # handy when debugging / in tests
        return f"Token({self.type.name}, {self.lexeme!r}, line={self.line})"


class Lexer:
    def __init__(self, source: str):
        self.source = source
        self.start = 0     # index where the current token begins
        self.current = 0   # index of the next character to consume
        self.line = 1
        self.tokens: list[Token] = []

    # -- low-level cursor helpers -----------------------------------------
    def _at_end(self) -> bool:
        return self.current >= len(self.source)

    def _advance(self) -> str:
        ch = self.source[self.current]
        self.current += 1
        return ch

    def _peek(self) -> str:
        return "\0" if self._at_end() else self.source[self.current]

    def _peek_next(self) -> str:
        if self.current + 1 >= len(self.source):
            return "\0"
        return self.source[self.current + 1]

    def _match(self, expected: str) -> bool:
        """Consume ``expected`` if it is next (for two-char operators)."""
        if self._at_end() or self.source[self.current] != expected:
            return False
        self.current += 1
        return True

    def _add(self, type_: TokenType, literal: object = None) -> None:
        text = self.source[self.start:self.current]
        self.tokens.append(Token(type_, text, literal, self.line))

    # -- main entry point --------------------------------------------------
    def tokenize(self) -> list[Token]:
        while not self._at_end():
            self.start = self.current
            self._scan_token()
        self.tokens.append(Token(TokenType.EOF, "", None, self.line))
        return self.tokens

    def _scan_token(self) -> None:
        ch = self._advance()

        if ch in " \r\t":
            return
        if ch == "\n":
            self.line += 1
            return
        if ch == "#":  # comment to end of line
            while self._peek() not in ("\n", "\0"):
                self._advance()
            return
        if ch in _SINGLE_CHAR:
            self._add(_SINGLE_CHAR[ch])
            return
        if ch == "=":
            self._add(TokenType.EQEQ if self._match("=") else TokenType.EQ)
            return
        if ch == "!":
            self._add(TokenType.BANGEQ if self._match("=") else TokenType.BANG)
            return
        if ch == "<":
            self._add(TokenType.LTE if self._match("=") else TokenType.LT)
            return
        if ch == ">":
            self._add(TokenType.GTE if self._match("=") else TokenType.GT)
            return
        if ch == "&":
            if self._match("&"):
                self._add(TokenType.AND)
                return
            raise LexError("unexpected '&' (did you mean '&&'?)", self.line)
        if ch == "|":
            if self._match("|"):
                self._add(TokenType.OR)
                return
            raise LexError("unexpected '|' (did you mean '||'?)", self.line)
        if ch == '"':
            self._string()
            return
        if ch.isdigit():
            self._number()
            return
        if ch.isalpha() or ch == "_":
            self._identifier()
            return
        raise LexError(f"unexpected character {ch!r}", self.line)

    # -- multi-character tokens --------------------------------------------
    def _string(self) -> None:
        chars: list[str] = []
        escapes = {"n": "\n", "t": "\t", '"': '"', "\\": "\\"}
        while self._peek() != '"' and not self._at_end():
            ch = self._advance()
            if ch == "\n":
                raise LexError("unterminated string (newline in string)", self.line)
            if ch == "\\":
                esc = self._advance()
                if esc not in escapes:
                    raise LexError(f"unknown escape sequence '\\{esc}'", self.line)
                chars.append(escapes[esc])
            else:
                chars.append(ch)
        if self._at_end():
            raise LexError("unterminated string", self.line)
        self._advance()  # closing quote
        self._add(TokenType.STRING, "".join(chars))

    def _number(self) -> None:
        while self._peek().isdigit():
            self._advance()
        is_float = False
        # A '.' only belongs to the number if a digit follows it.
        if self._peek() == "." and self._peek_next().isdigit():
            is_float = True
            self._advance()  # '.'
            while self._peek().isdigit():
                self._advance()
        text = self.source[self.start:self.current]
        self._add(TokenType.NUMBER, float(text) if is_float else int(text))

    def _identifier(self) -> None:
        while self._peek().isalnum() or self._peek() == "_":
            self._advance()
        text = self.source[self.start:self.current]
        self._add(KEYWORDS.get(text, TokenType.IDENT))
