import unittest

from mini import ast_nodes as ast
from mini.errors import ParseError
from mini.lexer import Lexer, TokenType
from mini.parser import Parser


def parse(source):
    return Parser(Lexer(source).tokenize()).parse()


def first_expr(source):
    """Parse `source;` and return the expression node."""
    stmt = parse(source + ";")[0]
    assert isinstance(stmt, ast.ExprStmt)
    return stmt.expression


class TestParser(unittest.TestCase):
    def test_multiplication_binds_tighter_than_addition(self):
        # 1 + 2 * 3  ->  Binary(1, +, Binary(2, *, 3))
        expr = first_expr("1 + 2 * 3")
        self.assertIsInstance(expr, ast.Binary)
        self.assertEqual(expr.operator.type, TokenType.PLUS)
        self.assertIsInstance(expr.right, ast.Binary)
        self.assertEqual(expr.right.operator.type, TokenType.STAR)

    def test_parentheses_override_precedence(self):
        # (1 + 2) * 3  ->  Binary(Binary(1, +, 2), *, 3)
        expr = first_expr("(1 + 2) * 3")
        self.assertEqual(expr.operator.type, TokenType.STAR)
        self.assertIsInstance(expr.left, ast.Binary)
        self.assertEqual(expr.left.operator.type, TokenType.PLUS)

    def test_comparison_below_addition(self):
        expr = first_expr("1 + 2 < 4")
        self.assertEqual(expr.operator.type, TokenType.LT)
        self.assertEqual(expr.left.operator.type, TokenType.PLUS)

    def test_and_binds_tighter_than_or(self):
        expr = first_expr("true || false && false")
        self.assertIsInstance(expr, ast.Logical)
        self.assertEqual(expr.operator.type, TokenType.OR)
        self.assertEqual(expr.right.operator.type, TokenType.AND)

    def test_assignment_is_right_associative(self):
        expr = first_expr("a = b = 1")
        self.assertIsInstance(expr, ast.Assign)
        self.assertIsInstance(expr.value, ast.Assign)

    def test_if_else_structure(self):
        stmt = parse("if (true) { print(1); } else { print(2); }")[0]
        self.assertIsInstance(stmt, ast.IfStmt)
        self.assertIsNotNone(stmt.else_branch)

    def test_while_and_function_decl(self):
        stmts = parse("fn f(x) { return x; } while (false) { print(1); }")
        self.assertIsInstance(stmts[0], ast.FunctionDecl)
        self.assertEqual([p.lexeme for p in stmts[0].params], ["x"])
        self.assertIsInstance(stmts[1], ast.WhileStmt)

    def test_missing_semicolon_raises(self):
        with self.assertRaises(ParseError):
            parse("let x = 1 print(x);")

    def test_invalid_assignment_target_raises(self):
        with self.assertRaises(ParseError):
            parse("1 = 2;")

    def test_unclosed_paren_raises(self):
        with self.assertRaises(ParseError):
            parse("print((1 + 2);")


if __name__ == "__main__":
    unittest.main()
