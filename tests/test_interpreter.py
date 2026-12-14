import unittest

from mini.cli import run_source
from mini.errors import MiniRuntimeError
from mini.interpreter import Interpreter


def run(source):
    """Execute Mini source, returning everything it printed as lines."""
    lines = []
    run_source(source, Interpreter(output=lines.append))
    return lines


class TestArithmetic(unittest.TestCase):
    def test_precedence(self):
        self.assertEqual(run("print(1 + 2 * 3);"), ["7"])
        self.assertEqual(run("print((1 + 2) * 3);"), ["9"])
        self.assertEqual(run("print(10 - 2 - 3);"), ["5"])  # left-assoc

    def test_division_and_modulo(self):
        self.assertEqual(run("print(7 / 2);"), ["3.5"])
        self.assertEqual(run("print(7 % 3);"), ["1"])
        self.assertEqual(run("print(8 / 2);"), ["4"])  # not "4.0"

    def test_unary(self):
        self.assertEqual(run("print(-5); print(!true); print(!0);"),
                         ["-5", "false", "false"])  # 0 is truthy in Mini

    def test_comparison_and_equality(self):
        self.assertEqual(
            run("print(1 < 2); print(2 <= 2); print(3 > 4);"
                "print(1 == 1.0); print(1 == true); print(1 != 2);"),
            ["true", "true", "false", "true", "false", "true"])

    def test_string_concatenation(self):
        self.assertEqual(run('print("a" + "b");'), ["ab"])

    def test_division_by_zero_raises(self):
        with self.assertRaises(MiniRuntimeError):
            run("print(1 / 0);")

    def test_type_error_raises(self):
        with self.assertRaises(MiniRuntimeError):
            run('print("a" - 1);')


class TestVariablesAndScope(unittest.TestCase):
    def test_let_and_assignment(self):
        self.assertEqual(run("let x = 1; x = x + 1; print(x);"), ["2"])

    def test_let_without_initializer_is_nil(self):
        self.assertEqual(run("let x; print(x);"), ["nil"])

    def test_chained_assignment(self):
        self.assertEqual(run("let a; let b; a = b = 5; print(a + b);"), ["10"])

    def test_block_shadowing(self):
        src = 'let x = "outer"; { let x = "inner"; print(x); } print(x);'
        self.assertEqual(run(src), ["inner", "outer"])

    def test_assignment_reaches_outer_scope(self):
        self.assertEqual(run("let x = 1; { x = 2; } print(x);"), ["2"])

    def test_undefined_variable_raises(self):
        with self.assertRaises(MiniRuntimeError):
            run("print(nope);")

    def test_assign_undeclared_raises(self):
        with self.assertRaises(MiniRuntimeError):
            run("nope = 1;")


class TestControlFlow(unittest.TestCase):
    def test_if_else(self):
        src = """
        let x = 10;
        if (x > 5) { print("big"); } else { print("small"); }
        if (x > 50) { print("huge"); } else { print("not huge"); }
        """
        self.assertEqual(run(src), ["big", "not huge"])

    def test_while_loop_sum(self):
        src = """
        let i = 1; let total = 0;
        while (i <= 100) { total = total + i; i = i + 1; }
        print(total);
        """
        self.assertEqual(run(src), ["5050"])

    def test_logical_short_circuit(self):
        # Right side would raise (undefined var) if it were evaluated.
        self.assertEqual(run("print(false && nope);"), ["false"])
        self.assertEqual(run("print(true || nope);"), ["true"])

    def test_logical_returns_operand(self):
        self.assertEqual(run("print(0 || 5);"), ["0"])  # 0 is truthy


class TestFunctions(unittest.TestCase):
    def test_function_and_return(self):
        src = "fn add(a, b) { return a + b; } print(add(2, 3));"
        self.assertEqual(run(src), ["5"])

    def test_recursion_factorial(self):
        src = """
        fn fact(n) { if (n <= 1) { return 1; } return n * fact(n - 1); }
        print(fact(10));
        """
        self.assertEqual(run(src), ["3628800"])

    def test_recursion_fibonacci(self):
        src = """
        fn fib(n) { if (n < 2) { return n; }
                     return fib(n - 1) + fib(n - 2); }
        print(fib(15));
        """
        self.assertEqual(run(src), ["610"])

    def test_closure_counter(self):
        src = """
        fn make_counter() {
            let count = 0;
            fn inc() { count = count + 1; return count; }
            return inc;
        }
        let c = make_counter();
        print(c()); print(c()); print(c());
        """
        self.assertEqual(run(src), ["1", "2", "3"])

    def test_no_return_is_nil(self):
        self.assertEqual(run("fn f() { let x = 1; } print(f());"), ["nil"])

    def test_wrong_arity_raises(self):
        with self.assertRaises(MiniRuntimeError):
            run("fn f(a) { return a; } print(f(1, 2));")

    def test_calling_non_function_raises(self):
        with self.assertRaises(MiniRuntimeError):
            run("let x = 1; x();")

    def test_builtins(self):
        self.assertEqual(run('print(len("hello")); print(sqrt(81));'
                             'print(abs(-3));'), ["5", "9", "3"])


if __name__ == "__main__":
    unittest.main()
