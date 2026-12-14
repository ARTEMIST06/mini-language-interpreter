import unittest

from mini.errors import LexError
from mini.lexer import Lexer, TokenType


def types(source):
    return [t.type for t in Lexer(source).tokenize()]


class TestLexer(unittest.TestCase):
    def test_numbers_int_and_float(self):
        tokens = Lexer("42 3.14").tokenize()
        self.assertEqual(tokens[0].literal, 42)
        self.assertIsInstance(tokens[0].literal, int)
        self.assertEqual(tokens[1].literal, 3.14)
        self.assertIsInstance(tokens[1].literal, float)

    def test_keywords_vs_identifiers(self):
        self.assertEqual(
            types("let letter if iffy"),
            [TokenType.LET, TokenType.IDENT, TokenType.IF,
             TokenType.IDENT, TokenType.EOF])

    def test_two_character_operators(self):
        self.assertEqual(
            types("== != <= >= && || = ! < >"),
            [TokenType.EQEQ, TokenType.BANGEQ, TokenType.LTE, TokenType.GTE,
             TokenType.AND, TokenType.OR, TokenType.EQ, TokenType.BANG,
             TokenType.LT, TokenType.GT, TokenType.EOF])

    def test_string_with_escapes(self):
        tokens = Lexer(r'"a\nb\"c"').tokenize()
        self.assertEqual(tokens[0].literal, 'a\nb"c')

    def test_comments_and_line_numbers(self):
        tokens = Lexer("let x = 1; # set x\nprint(x);").tokenize()
        print_tok = [t for t in tokens if t.lexeme == "print"][0]
        self.assertEqual(print_tok.line, 2)

    def test_unterminated_string_raises(self):
        with self.assertRaises(LexError):
            Lexer('"oops').tokenize()

    def test_unexpected_character_raises(self):
        with self.assertRaises(LexError):
            Lexer("let x = @;").tokenize()

    def test_single_ampersand_raises(self):
        with self.assertRaises(LexError):
            Lexer("true & false").tokenize()


if __name__ == "__main__":
    unittest.main()
