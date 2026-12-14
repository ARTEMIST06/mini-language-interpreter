"""Abstract Syntax Tree (AST) node definitions.

The parser turns a flat list of tokens into a tree of these nodes. The
tree shape encodes operator precedence: ``1 + 2 * 3`` becomes
``Binary(1, +, Binary(2, *, 3))``, so the interpreter just walks the tree
and precedence is already handled.

Nodes are plain dataclasses with no behaviour; all execution logic lives
in ``interpreter.py`` (a tree-walking interpreter).
"""

from dataclasses import dataclass, field

from .lexer import Token


# --------------------------------------------------------------------------
# Expressions (produce a value)
# --------------------------------------------------------------------------
@dataclass
class Literal:
    value: object  # int | float | str | bool | None


@dataclass
class Variable:
    name: Token


@dataclass
class Unary:
    operator: Token  # '-' or '!'
    right: object


@dataclass
class Binary:
    left: object
    operator: Token
    right: object


@dataclass
class Logical:
    """``&&`` / ``||`` — separate from Binary because they short-circuit."""
    left: object
    operator: Token
    right: object


@dataclass
class Assign:
    name: Token
    value: object


@dataclass
class Call:
    callee: object          # usually a Variable
    paren: Token            # closing paren, for error line numbers
    arguments: list = field(default_factory=list)


# --------------------------------------------------------------------------
# Statements (perform an action)
# --------------------------------------------------------------------------
@dataclass
class ExprStmt:
    expression: object


@dataclass
class LetStmt:
    name: Token
    initializer: object | None  # None means `let x;` -> value is nil


@dataclass
class Block:
    statements: list


@dataclass
class IfStmt:
    condition: object
    then_branch: object
    else_branch: object | None


@dataclass
class WhileStmt:
    condition: object
    body: object


@dataclass
class FunctionDecl:
    name: Token
    params: list  # list[Token]
    body: list    # list of statements


@dataclass
class ReturnStmt:
    keyword: Token
    value: object | None
