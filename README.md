# Mini — a small language interpreter

A complete interpreter for **Mini**, a small dynamically-typed scripting
language, written from scratch in pure Python (standard library only, no
dependencies). It has a hand-written lexer, a recursive-descent parser
that builds an Abstract Syntax Tree, and a tree-walking interpreter with
lexical scoping, first-class functions and closures.

```mini
fn fib(n) {
    if (n < 2) { return n; }
    return fib(n - 1) + fib(n - 2);
}
print(fib(15));   # 610
```

## Quick start

Requires Python 3.10+.

```bash
# Run a program
python main.py examples/fibonacci.mini
python main.py examples/fizzbuzz.mini
python main.py examples/closures.mini

# Interactive REPL (bare expressions echo their value)
python main.py
# mini> let x = 6;
# mini> x * 7
# 42

# One-liner
python main.py -e 'print(1 + 2 * 3);'   # 7

# Tests (44 tests, standard-library unittest)
python -m unittest discover -s tests -v
```

Exit codes: `0` success, `1` Mini lex/parse/runtime error, `2` usage
error such as a missing file.

## The language

| Feature | Syntax |
|---|---|
| Variables | `let x = 10;`  ·  `let y;` (value is `nil`)  ·  `x = x + 1;` |
| Numbers | integers and floats: `42`, `3.14` (`7 / 2` → `3.5`) |
| Strings | `"hello"`, escapes `\n \t \" \\`, concatenation with `+` |
| Booleans | `true`, `false` — only `false` and `nil` are falsy (`0` is truthy) |
| Arithmetic | `+  -  *  /  %`, unary `-` |
| Comparison | `<  <=  >  >=  ==  !=` (`1 == 1.0` is true, `1 == true` is false) |
| Logic | `&&`, `\|\|`, `!` — short-circuiting, returns the deciding operand |
| Conditionals | `if (cond) { ... } else { ... }` |
| Loops | `while (cond) { ... }` |
| Functions | `fn add(a, b) { return a + b; }` — recursion and closures supported |
| Comments | `# to end of line` |
| Builtins | `print(...)`, `len(s)`, `sqrt(n)`, `abs(n)`, `clock()` |

Statements end with `;`. Blocks `{ ... }` create a new scope: a `let`
inside a block shadows an outer variable of the same name, while plain
assignment writes through to the scope where the variable was declared.

Closures work because a function value captures the environment in which
it was declared:

```mini
fn make_counter() {
    let count = 0;
    fn inc() { count = count + 1; return count; }
    return inc;
}
let c = make_counter();
print(c());  # 1
print(c());  # 2 — count survives after make_counter has returned
```

## Architecture

```
source text ──▶ Lexer ──▶ tokens ──▶ Parser ──▶ AST ──▶ Interpreter ──▶ output
              lexer.py             parser.py         interpreter.py
```

| File | Role |
|---|---|
| `mini/lexer.py` | Scans source character by character into tokens (numbers, strings, identifiers, keywords, operators), tracking line numbers for error messages. Discards whitespace and `#` comments. |
| `mini/ast_nodes.py` | Plain dataclasses for every expression/statement node. No behaviour — the tree shape itself encodes precedence. |
| `mini/parser.py` | Recursive-descent parser: one method per grammar rule / precedence level, each calling the next-tighter level. This call chain is what makes `1 + 2 * 3` parse as `1 + (2 * 3)`. |
| `mini/interpreter.py` | Tree-walking evaluator. Walks the AST and executes nodes directly (no bytecode). Variables live in chained `Environment` scopes; `return` is implemented by raising a private exception that unwinds to the call site. |
| `mini/errors.py` | One error hierarchy (`LexError`, `ParseError`, `MiniRuntimeError`) so the CLI catches a single base class while tests can assert per stage. |
| `mini/cli.py` | File runner, `-e` one-liner mode, and the REPL (persistent state, multi-line input while braces are unbalanced, bare expressions echo their value). |
| `main.py` | Entry point. |
| `examples/` | `fibonacci.mini`, `fizzbuzz.mini`, `closures.mini`. |
| `tests/` | 44 `unittest` tests across lexer, parser and interpreter. |

### How it works, step by step

1. **Lexing.** `let x = 1 + 2;` becomes the token stream
   `LET IDENT(x) EQ NUMBER(1) PLUS NUMBER(2) SEMICOLON EOF`. Two-character
   operators (`==`, `<=`, `&&`, …) are recognised by peeking at the next
   character. An unexpected character or unterminated string raises a
   `LexError` with the line number.
2. **Parsing.** The parser consumes tokens and builds a tree. Precedence
   levels, loosest first: assignment → `||` → `&&` → equality →
   comparison → `+ -` → `* / %` → unary → call → primary (literals,
   variables, parenthesised expressions). Assignment is right-associative
   (`a = b = 1` works) and only a variable is a valid target.
3. **Interpreting.** Each AST node type has a handler method
   (`_exec_WhileStmt`, `_eval_Binary`, …) dispatched by node class name.
   Binary operators type-check their operands, so `"a" - 1` is a clean
   runtime error with a line number, not a Python traceback. `&&`/`||`
   evaluate the right side only when needed (short-circuit), which the
   tests verify by putting an undefined variable on the skipped side.
4. **Scoping & closures.** Every block and function call creates a new
   `Environment` linked to its enclosing one. Lookup and assignment walk
   the chain outward. A function value stores the environment where it
   was *declared*, so it keeps access to those variables after the
   declaring scope exits — that captured environment is the closure.
   Recursion works because the function's name is defined in that same
   environment before the function is ever called.
5. **Return.** `return` raises a private `_Return` exception carrying the
   value; the function-call handler catches it. This unwinds correctly
   through nested blocks and loops without threading flags everywhere.

## Tests

```bash
python -m unittest discover -s tests -v   # Ran 44 tests — OK
```

- `tests/test_lexer.py` — token types, int/float literals, keyword vs
  identifier, two-character operators, string escapes, comments and line
  numbers, lex errors.
- `tests/test_parser.py` — precedence encoded in tree shape (`*` over
  `+`, parentheses, comparison below addition, `&&` over `||`),
  right-associative assignment, if/else and function structure, parse
  errors.
- `tests/test_interpreter.py` — arithmetic/precedence results, division
  and modulo, truthiness, equality rules, block shadowing, assignment
  reaching outer scopes, if/else, while-loop sum 1..100 = 5050,
  short-circuiting, recursion (factorial, Fibonacci), closure counter,
  arity and type errors, builtins.

## Honest limitations

- **Tree-walking, not compiled** — no bytecode or JIT, so it is far
  slower than a production language; deep recursion is bounded by
  Python's own recursion limit (reported as a Mini runtime error rather
  than crashing).
- No arrays/lists, dictionaries, classes, `for` loops, string indexing,
  or module/import system — deliberately kept small so every part is
  explainable end to end.
- No static type checking: type errors surface at runtime with a line
  number. No error recovery — the first lex/parse error stops the run
  (no attempt to resynchronise and report multiple errors).
- `else if` chains work (an `else` followed by an `if` statement) but
  there is no dedicated `elif` keyword.
- The REPL's multi-line detection is a simple brace/paren balance count,
  so braces inside string literals can confuse it.
