"""Recursive-descent parser for Mini.

Grammar (lowest to highest precedence). Each precedence level is one
method, and each method calls the next-higher level for its operands —
that call chain *is* how precedence is enforced:

    program     -> declaration* EOF
    declaration -> fnDecl | letDecl | statement
    fnDecl      -> "fn" IDENT "(" params? ")" block
    letDecl     -> "let" IDENT ("=" expression)? ";"
    statement   -> ifStmt | whileStmt | returnStmt | block | exprStmt
    ifStmt      -> "if" "(" expression ")" statement ("else" statement)?
    whileStmt   -> "while" "(" expression ")" statement
    returnStmt  -> "return" expression? ";"
    block       -> "{" declaration* "}"
    exprStmt    -> expression ";"

    expression  -> assignment
    assignment  -> IDENT "=" assignment | logicOr      (right-associative)
    logicOr     -> logicAnd ("||" logicAnd)*
    logicAnd    -> equality ("&&" equality)*
    equality    -> comparison (("==" | "!=") comparison)*
    comparison  -> term (("<" | "<=" | ">" | ">=") term)*
    term        -> factor (("+" | "-") factor)*
    factor      -> unary (("*" | "/" | "%") unary)*
    unary       -> ("!" | "-") unary | call
    call        -> primary ("(" arguments? ")")*
    primary     -> NUMBER | STRING | "true" | "false" | IDENT
                   | "(" expression ")"
"""

from . import ast_nodes as ast
from .errors import ParseError
from .lexer import Token, TokenType


class Parser:
    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.current = 0

    # -- token cursor helpers ----------------------------------------------
    def _peek(self) -> Token:
        return self.tokens[self.current]

    def _previous(self) -> Token:
        return self.tokens[self.current - 1]

    def _at_end(self) -> bool:
        return self._peek().type is TokenType.EOF

    def _advance(self) -> Token:
        if not self._at_end():
            self.current += 1
        return self._previous()

    def _check(self, type_: TokenType) -> bool:
        return not self._at_end() and self._peek().type is type_

    def _match(self, *types: TokenType) -> bool:
        if any(self._check(t) for t in types):
            self._advance()
            return True
        return False

    def _consume(self, type_: TokenType, message: str) -> Token:
        if self._check(type_):
            return self._advance()
        tok = self._peek()
        raise ParseError(f"{message} (got {tok.lexeme!r})", tok.line)

    # -- entry point ---------------------------------------------------------
    def parse(self) -> list:
        statements = []
        while not self._at_end():
            statements.append(self._declaration())
        return statements

    # -- declarations & statements -------------------------------------------
    def _declaration(self):
        if self._match(TokenType.FN):
            return self._function_decl()
        if self._match(TokenType.LET):
            return self._let_decl()
        return self._statement()

    def _function_decl(self) -> ast.FunctionDecl:
        name = self._consume(TokenType.IDENT, "expected function name after 'fn'")
        self._consume(TokenType.LPAREN, "expected '(' after function name")
        params: list[Token] = []
        if not self._check(TokenType.RPAREN):
            while True:
                params.append(
                    self._consume(TokenType.IDENT, "expected parameter name"))
                if not self._match(TokenType.COMMA):
                    break
        self._consume(TokenType.RPAREN, "expected ')' after parameters")
        self._consume(TokenType.LBRACE, "expected '{' before function body")
        body = self._block_statements()
        return ast.FunctionDecl(name, params, body)

    def _let_decl(self) -> ast.LetStmt:
        name = self._consume(TokenType.IDENT, "expected variable name after 'let'")
        initializer = None
        if self._match(TokenType.EQ):
            initializer = self._expression()
        self._consume(TokenType.SEMICOLON, "expected ';' after variable declaration")
        return ast.LetStmt(name, initializer)

    def _statement(self):
        if self._match(TokenType.IF):
            return self._if_stmt()
        if self._match(TokenType.WHILE):
            return self._while_stmt()
        if self._match(TokenType.RETURN):
            return self._return_stmt()
        if self._match(TokenType.LBRACE):
            return ast.Block(self._block_statements())
        return self._expr_stmt()

    def _if_stmt(self) -> ast.IfStmt:
        self._consume(TokenType.LPAREN, "expected '(' after 'if'")
        condition = self._expression()
        self._consume(TokenType.RPAREN, "expected ')' after if condition")
        then_branch = self._statement()
        else_branch = self._statement() if self._match(TokenType.ELSE) else None
        return ast.IfStmt(condition, then_branch, else_branch)

    def _while_stmt(self) -> ast.WhileStmt:
        self._consume(TokenType.LPAREN, "expected '(' after 'while'")
        condition = self._expression()
        self._consume(TokenType.RPAREN, "expected ')' after while condition")
        return ast.WhileStmt(condition, self._statement())

    def _return_stmt(self) -> ast.ReturnStmt:
        keyword = self._previous()
        value = None if self._check(TokenType.SEMICOLON) else self._expression()
        self._consume(TokenType.SEMICOLON, "expected ';' after return value")
        return ast.ReturnStmt(keyword, value)

    def _block_statements(self) -> list:
        """Parse declarations until the matching '}' (already past '{')."""
        statements = []
        while not self._check(TokenType.RBRACE) and not self._at_end():
            statements.append(self._declaration())
        self._consume(TokenType.RBRACE, "expected '}' after block")
        return statements

    def _expr_stmt(self) -> ast.ExprStmt:
        expr = self._expression()
        self._consume(TokenType.SEMICOLON, "expected ';' after expression")
        return ast.ExprStmt(expr)

    # -- expressions, one method per precedence level -------------------------
    def _expression(self):
        return self._assignment()

    def _assignment(self):
        expr = self._logic_or()
        if self._match(TokenType.EQ):
            equals = self._previous()
            value = self._assignment()  # right-associative: a = b = 1
            if isinstance(expr, ast.Variable):
                return ast.Assign(expr.name, value)
            raise ParseError("invalid assignment target", equals.line)
        return expr

    def _logic_or(self):
        expr = self._logic_and()
        while self._match(TokenType.OR):
            operator = self._previous()
            expr = ast.Logical(expr, operator, self._logic_and())
        return expr

    def _logic_and(self):
        expr = self._equality()
        while self._match(TokenType.AND):
            operator = self._previous()
            expr = ast.Logical(expr, operator, self._equality())
        return expr

    def _equality(self):
        expr = self._comparison()
        while self._match(TokenType.EQEQ, TokenType.BANGEQ):
            operator = self._previous()
            expr = ast.Binary(expr, operator, self._comparison())
        return expr

    def _comparison(self):
        expr = self._term()
        while self._match(TokenType.LT, TokenType.LTE,
                          TokenType.GT, TokenType.GTE):
            operator = self._previous()
            expr = ast.Binary(expr, operator, self._term())
        return expr

    def _term(self):
        expr = self._factor()
        while self._match(TokenType.PLUS, TokenType.MINUS):
            operator = self._previous()
            expr = ast.Binary(expr, operator, self._factor())
        return expr

    def _factor(self):
        expr = self._unary()
        while self._match(TokenType.STAR, TokenType.SLASH, TokenType.PERCENT):
            operator = self._previous()
            expr = ast.Binary(expr, operator, self._unary())
        return expr

    def _unary(self):
        if self._match(TokenType.BANG, TokenType.MINUS):
            operator = self._previous()
            return ast.Unary(operator, self._unary())
        return self._call()

    def _call(self):
        expr = self._primary()
        while self._match(TokenType.LPAREN):
            arguments = []
            if not self._check(TokenType.RPAREN):
                while True:
                    arguments.append(self._expression())
                    if not self._match(TokenType.COMMA):
                        break
            paren = self._consume(TokenType.RPAREN, "expected ')' after arguments")
            expr = ast.Call(expr, paren, arguments)
        return expr

    def _primary(self):
        if self._match(TokenType.FALSE):
            return ast.Literal(False)
        if self._match(TokenType.TRUE):
            return ast.Literal(True)
        if self._match(TokenType.NUMBER, TokenType.STRING):
            return ast.Literal(self._previous().literal)
        if self._match(TokenType.IDENT):
            return ast.Variable(self._previous())
        if self._match(TokenType.LPAREN):
            expr = self._expression()
            self._consume(TokenType.RPAREN, "expected ')' after expression")
            return expr
        tok = self._peek()
        raise ParseError(f"expected expression, got {tok.lexeme!r}", tok.line)
