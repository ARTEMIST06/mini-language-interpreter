"""Tree-walking interpreter for Mini.

The interpreter walks the AST produced by the parser and executes each
node directly — there is no bytecode or compilation step. Variables live
in ``Environment`` objects chained to their enclosing scope, which gives
block scoping and closures for free.

``return`` is implemented with a Python exception (``_Return``): it
unwinds through nested blocks/loops straight to the function call, which
is exactly the control flow a return statement needs.
"""

import math
import time
from typing import Callable

from . import ast_nodes as ast
from .errors import MiniRuntimeError
from .lexer import Token, TokenType


def stringify(value: object) -> str:
    """How a Mini value is shown by ``print`` and the REPL."""
    if value is None:
        return "nil"
    if isinstance(value, bool):  # check before int: bool is an int subclass
        return "true" if value else "false"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))  # print 4, not 4.0, for 8 / 2
    if isinstance(value, (MiniFunction, BuiltinFunction)):
        return f"<fn {value.name}>"
    return str(value)


def is_truthy(value: object) -> bool:
    """Only ``false`` and ``nil`` are falsy (0 and "" are truthy)."""
    return value is not None and value is not False


class Environment:
    """A scope: a dict of names plus a link to the enclosing scope."""

    def __init__(self, enclosing: "Environment | None" = None):
        self.values: dict[str, object] = {}
        self.enclosing = enclosing

    def define(self, name: str, value: object) -> None:
        self.values[name] = value

    def get(self, name: Token) -> object:
        if name.lexeme in self.values:
            return self.values[name.lexeme]
        if self.enclosing is not None:
            return self.enclosing.get(name)
        raise MiniRuntimeError(f"undefined variable '{name.lexeme}'", name.line)

    def assign(self, name: Token, value: object) -> None:
        if name.lexeme in self.values:
            self.values[name.lexeme] = value
            return
        if self.enclosing is not None:
            self.enclosing.assign(name, value)
            return
        raise MiniRuntimeError(
            f"cannot assign to undefined variable '{name.lexeme}' "
            f"(declare it first with 'let')", name.line)


class _Return(Exception):
    def __init__(self, value: object):
        self.value = value


class BuiltinFunction:
    def __init__(self, name: str, arity: int | None, func: Callable):
        self.name = name
        self.arity = arity  # None = any number of arguments
        self.func = func

    def call(self, interpreter: "Interpreter", args: list, line: int):
        if self.arity is not None and len(args) != self.arity:
            raise MiniRuntimeError(
                f"'{self.name}' expects {self.arity} argument(s), "
                f"got {len(args)}", line)
        return self.func(interpreter, args, line)


class MiniFunction:
    """A user function plus the environment where it was *declared*.

    Capturing the defining environment is what makes closures work: the
    function can still see (and mutate) variables from its birthplace
    scope after that scope has finished executing.
    """

    def __init__(self, declaration: ast.FunctionDecl, closure: Environment):
        self.declaration = declaration
        self.closure = closure
        self.name = declaration.name.lexeme

    def call(self, interpreter: "Interpreter", args: list, line: int):
        params = self.declaration.params
        if len(args) != len(params):
            raise MiniRuntimeError(
                f"'{self.name}' expects {len(params)} argument(s), "
                f"got {len(args)}", line)
        env = Environment(self.closure)
        for param, arg in zip(params, args):
            env.define(param.lexeme, arg)
        try:
            interpreter.execute_block(self.declaration.body, env)
        except _Return as ret:
            return ret.value
        return None  # fell off the end without `return` -> nil


class Interpreter:
    def __init__(self, output: Callable[[str], None] = print):
        self.output = output
        self.globals = Environment()
        self.environment = self.globals
        self._install_builtins()

    def _install_builtins(self) -> None:
        def _print(_interp, args, _line):
            self.output(" ".join(stringify(a) for a in args))
            return None

        def _clock(_interp, _args, _line):
            return time.time()

        def _sqrt(_interp, args, line):
            self._require_numbers("sqrt", args, line)
            if args[0] < 0:
                raise MiniRuntimeError("sqrt of a negative number", line)
            return math.sqrt(args[0])

        def _abs(_interp, args, line):
            self._require_numbers("abs", args, line)
            return abs(args[0])

        def _len(_interp, args, line):
            if not isinstance(args[0], str):
                raise MiniRuntimeError("len() expects a string", line)
            return len(args[0])

        self.globals.define("print", BuiltinFunction("print", None, _print))
        self.globals.define("clock", BuiltinFunction("clock", 0, _clock))
        self.globals.define("sqrt", BuiltinFunction("sqrt", 1, _sqrt))
        self.globals.define("abs", BuiltinFunction("abs", 1, _abs))
        self.globals.define("len", BuiltinFunction("len", 1, _len))

    @staticmethod
    def _require_numbers(name: str, args: list, line: int) -> None:
        for arg in args:
            if isinstance(arg, bool) or not isinstance(arg, (int, float)):
                raise MiniRuntimeError(f"{name}() expects a number", line)

    # -- statements ----------------------------------------------------------
    def interpret(self, statements: list) -> None:
        for stmt in statements:
            self.execute(stmt)

    def execute(self, stmt) -> None:
        method = getattr(self, f"_exec_{type(stmt).__name__}", None)
        if method is None:  # pragma: no cover - defensive
            raise MiniRuntimeError(f"cannot execute {type(stmt).__name__}")
        method(stmt)

    def execute_block(self, statements: list, env: Environment) -> None:
        previous = self.environment
        try:
            self.environment = env
            for stmt in statements:
                self.execute(stmt)
        finally:
            self.environment = previous  # restore even on return/error

    def _exec_ExprStmt(self, stmt: ast.ExprStmt) -> None:
        self.evaluate(stmt.expression)

    def _exec_LetStmt(self, stmt: ast.LetStmt) -> None:
        value = self.evaluate(stmt.initializer) if stmt.initializer else None
        self.environment.define(stmt.name.lexeme, value)

    def _exec_Block(self, stmt: ast.Block) -> None:
        self.execute_block(stmt.statements, Environment(self.environment))

    def _exec_IfStmt(self, stmt: ast.IfStmt) -> None:
        if is_truthy(self.evaluate(stmt.condition)):
            self.execute(stmt.then_branch)
        elif stmt.else_branch is not None:
            self.execute(stmt.else_branch)

    def _exec_WhileStmt(self, stmt: ast.WhileStmt) -> None:
        while is_truthy(self.evaluate(stmt.condition)):
            self.execute(stmt.body)

    def _exec_FunctionDecl(self, stmt: ast.FunctionDecl) -> None:
        # Define before capturing so the function can call itself.
        self.environment.define(
            stmt.name.lexeme, MiniFunction(stmt, self.environment))

    def _exec_ReturnStmt(self, stmt: ast.ReturnStmt) -> None:
        value = self.evaluate(stmt.value) if stmt.value is not None else None
        raise _Return(value)

    # -- expressions -----------------------------------------------------------
    def evaluate(self, expr):
        method = getattr(self, f"_eval_{type(expr).__name__}", None)
        if method is None:  # pragma: no cover - defensive
            raise MiniRuntimeError(f"cannot evaluate {type(expr).__name__}")
        return method(expr)

    def _eval_Literal(self, expr: ast.Literal):
        return expr.value

    def _eval_Variable(self, expr: ast.Variable):
        return self.environment.get(expr.name)

    def _eval_Assign(self, expr: ast.Assign):
        value = self.evaluate(expr.value)
        self.environment.assign(expr.name, value)
        return value

    def _eval_Logical(self, expr: ast.Logical):
        left = self.evaluate(expr.left)
        if expr.operator.type is TokenType.OR:
            if is_truthy(left):
                return left  # short-circuit: right side never runs
        elif not is_truthy(left):
            return left
        return self.evaluate(expr.right)

    def _eval_Unary(self, expr: ast.Unary):
        right = self.evaluate(expr.right)
        if expr.operator.type is TokenType.BANG:
            return not is_truthy(right)
        # unary minus
        self._check_number(expr.operator, right)
        return -right

    def _eval_Call(self, expr: ast.Call):
        callee = self.evaluate(expr.callee)
        args = [self.evaluate(a) for a in expr.arguments]
        if not isinstance(callee, (MiniFunction, BuiltinFunction)):
            raise MiniRuntimeError(
                f"'{stringify(callee)}' is not callable", expr.paren.line)
        return callee.call(self, args, expr.paren.line)

    def _eval_Binary(self, expr: ast.Binary):
        left = self.evaluate(expr.left)
        right = self.evaluate(expr.right)
        op = expr.operator

        if op.type is TokenType.EQEQ:
            return self._values_equal(left, right)
        if op.type is TokenType.BANGEQ:
            return not self._values_equal(left, right)
        if op.type is TokenType.PLUS:
            if isinstance(left, str) and isinstance(right, str):
                return left + right  # string concatenation
            self._check_numbers(op, left, right)
            return left + right

        # Everything below is numeric-only.
        self._check_numbers(op, left, right)
        if op.type is TokenType.MINUS:
            return left - right
        if op.type is TokenType.STAR:
            return left * right
        if op.type is TokenType.SLASH:
            if right == 0:
                raise MiniRuntimeError("division by zero", op.line)
            return left / right
        if op.type is TokenType.PERCENT:
            if right == 0:
                raise MiniRuntimeError("modulo by zero", op.line)
            return left % right
        if op.type is TokenType.LT:
            return left < right
        if op.type is TokenType.LTE:
            return left <= right
        if op.type is TokenType.GT:
            return left > right
        if op.type is TokenType.GTE:
            return left >= right
        raise MiniRuntimeError(f"unknown operator {op.lexeme!r}", op.line)

    # -- helpers -----------------------------------------------------------------
    @staticmethod
    def _values_equal(left, right) -> bool:
        # Mini is dynamically typed but `1 == true` should be false even
        # though Python says True == 1, so bools only equal bools.
        if isinstance(left, bool) or isinstance(right, bool):
            return type(left) is type(right) and left == right
        if type(left) is not type(right):
            # int/float still compare numerically: 1 == 1.0 is true.
            if isinstance(left, (int, float)) and isinstance(right, (int, float)):
                return left == right
            return False
        return left == right

    @staticmethod
    def _check_number(operator: Token, operand) -> None:
        if isinstance(operand, bool) or not isinstance(operand, (int, float)):
            raise MiniRuntimeError(
                f"operand of '{operator.lexeme}' must be a number, "
                f"got {stringify(operand)!r}", operator.line)

    def _check_numbers(self, operator: Token, left, right) -> None:
        self._check_number(operator, left)
        self._check_number(operator, right)
