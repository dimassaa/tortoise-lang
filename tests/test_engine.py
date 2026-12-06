import unittest

from tortoise.engine import Interpreter, TortoiseError, compile_source


class Base(unittest.TestCase):
    def run_src(self, source: str, seed=None):
        interp = Interpreter(seed=seed)
        drawing = interp.run(compile_source(source))
        return interp, drawing

    def stack(self, source: str):
        interp, _ = self.run_src(source)
        return interp.stack

    def assert_error(self, source: str, fragment: str):
        with self.assertRaises(TortoiseError) as ctx:
            self.run_src(source)
        self.assertIn(fragment, ctx.exception.message)


class TestLexer(Base):
    def test_nested_block_comment(self):
        # F(n) inside a comment used to terminate it early and hang the lexer.
        self.assertEqual(self.stack("( F(n) = F(n-1) ) 5"), [5])

    def test_nested_comments_are_balanced(self):
        self.assertEqual(self.stack("( a (b (c)) d ) 1 2 +"), [3])

    def test_line_comments(self):
        self.assertEqual(self.stack("1 # ignored 2\n2 +"), [3])

    def test_strings_keep_case_and_escapes(self):
        interp, _ = self.run_src('"Hello \\"world\\"" color')
        self.assertEqual(interp.color, 'Hello "world"')

    def test_unterminated_string(self):
        self.assert_error('"oops', "unterminated string")

    def test_unterminated_comment(self):
        self.assert_error("( oops", "unterminated")

    def test_stray_closing_paren_is_an_error_not_a_hang(self):
        self.assert_error("1 ) 2", "unexpected character")

    def test_number_forms(self):
        self.assertEqual(self.stack("1 -2.5 3e2"), [1, -2.5, 300.0])


class TestControl(Base):
    def test_factorial_by_recursion(self):
        self.assertEqual(
            self.stack(
                ": fact dup 1 > if dup 1- fact * else drop 1 end ; 6 fact"
            ),
            [720],
        )

    def test_if_else_truthiness(self):
        self.assertEqual(self.stack("1 if 10 else 20 end 0 if 30 else 40 end"), [10, 40])

    def test_repeat_exposes_i(self):
        self.assertEqual(self.stack("4 repeat i end"), [0, 1, 2, 3])

    def test_nested_repeat_uses_innermost_i(self):
        self.assertEqual(
            self.stack("2 repeat 3 repeat i end 99 end"),
            [0, 1, 2, 99, 0, 1, 2, 99],
        )

    def test_return_stack(self):
        self.assertEqual(self.stack("42 >r 7 r> +"), [49])
        self.assertEqual(self.stack("9 >r r@ r> +"), [18])

    def test_return_stack_underflow(self):
        self.assert_error("r>", "return stack is empty")

    def test_negative_repeat_is_rejected(self):
        self.assert_error("-1 repeat end", "repeat count")

    def test_recursion_limit_is_reported(self):
        self.assert_error(": f f ; f", "call depth limit")

    def test_redefinition_wins(self):
        self.assertEqual(self.stack(": f 1 ; : f 2 ; f"), [2])


class TestWords(Base):
    def test_arithmetic(self):
        self.assertEqual(self.stack("2 3 + 4 * 10 3 mod"), [20, 1])
        self.assertEqual(self.stack("1 2 /"), [0.5])

    def test_division_by_zero(self):
        self.assert_error("1 0 /", "division by zero")

    def test_comparisons(self):
        self.assertEqual(
            self.stack("1 2 < 2 2 <= 3 2 > 2 3 >= 2 2 = 2 3 <>"),
            [1, 1, 1, 0, 1, 1],
        )

    def test_stack_ops(self):
        self.assertEqual(self.stack("1 2 over"), [1, 2, 1])
        self.assertEqual(self.stack("1 2 3 rot"), [2, 3, 1])
        self.assertEqual(self.stack("1 2 nip"), [2])
        self.assertEqual(self.stack("1 2 tuck"), [2, 1, 2])
        self.assertEqual(self.stack("1 2 2dup"), [1, 2, 1, 2])

    def test_underflow(self):
        self.assert_error("drop", "needs 1 value")

    def test_unknown_word(self):
        self.assert_error("nope", "unknown word 'nope'")

    def test_hsl_and_rgb(self):
        self.assertEqual(self.stack("200 50 40 hsl"), ["hsl(200 50% 40%)"])
        self.assertEqual(self.stack("10 20 30 rgb"), ["rgb(10,20,30)"])

    def test_numbers_are_needed(self):
        self.assert_error('"red" 1 +', "expects a number")

    def test_rand_is_deterministic_for_a_seed(self):
        a = self.stack("3 seed 3 repeat rand end")
        b = self.stack("3 seed 3 repeat rand end")
        self.assertEqual(a, b)
        self.assertTrue(all(0 <= value < 1 for value in a))


class TestTurtle(Base):
    def test_square_geometry(self):
        _, drawing = self.run_src("4 repeat 10 fd 90 lt end")
        self.assertEqual(len(drawing.strokes), 1)
        stroke = drawing.strokes[0]
        self.assertEqual(stroke.points[0], (0.0, 0.0))
        self.assertAlmostEqual(stroke.points[1][0], 10.0)
        self.assertAlmostEqual(stroke.points[2][1], 10.0)
        bounds = drawing.bounds()
        for got, want in zip(bounds, (0.0, 0.0, 10.0, 10.0)):
            self.assertAlmostEqual(got, want)

    def test_penup_breaks_the_stroke(self):
        _, drawing = self.run_src("10 fd pu 10 fd pd 10 fd")
        self.assertEqual(len(drawing.strokes), 2)
        # The pen-up move is not part of the second stroke, which starts at x=20.
        self.assertAlmostEqual(drawing.strokes[1].points[0][0], 20.0)

    def test_quarter_arc(self):
        _, drawing = self.run_src("90 seth 10 90 arc")
        end = drawing.strokes[0].points[-1]
        self.assertAlmostEqual(end[0], -10.0, places=6)
        self.assertAlmostEqual(end[1], 10.0, places=6)
        self.assertAlmostEqual(drawing.bounds()[0], -10.0, places=6)

    def test_four_arcs_close_a_circle(self):
        _, drawing = self.run_src("10 0 setxy 90 seth 4 repeat 10 90 arc end")
        xs = [p[0] for p in drawing.strokes[0].points]
        ys = [p[1] for p in drawing.strokes[0].points]
        self.assertAlmostEqual(min(xs), -10.0, places=6)
        self.assertAlmostEqual(max(xs), 10.0, places=6)
        self.assertAlmostEqual(min(ys), -10.0, places=6)
        self.assertAlmostEqual(max(ys), 10.0, places=6)
        self.assertAlmostEqual(drawing.strokes[0].points[-1][0], 10.0, places=6)
        self.assertAlmostEqual(drawing.strokes[0].points[-1][1], 0.0, places=6)

    def test_fill_closes_and_marks_the_path(self):
        _, drawing = self.run_src("3 repeat 10 fd 120 lt end fill")
        self.assertEqual(len(drawing.strokes), 1)
        self.assertTrue(drawing.strokes[0].fill)
        self.assertGreaterEqual(len(drawing.strokes[0].points), 4)

    def test_fill_without_a_path(self):
        self.assert_error("fill", "fill needs a path")

    def test_dot_and_color(self):
        _, drawing = self.run_src('"#123456" color 5 5 setxy 2 dot')
        self.assertEqual(len(drawing.dots), 1)
        dot = drawing.dots[0]
        self.assertEqual((dot.x, dot.y, dot.radius, dot.color), (5, 5, 2, "#123456"))

    def test_background(self):
        _, drawing = self.run_src('"#000000" background')
        self.assertEqual(drawing.background, "#000000")

    def test_negative_arc_radius_is_rejected(self):
        self.assert_error("-5 90 arc", "radius must be positive")


class TestMetadata(unittest.TestCase):
    def test_parse_program_returns_ast(self):
        nodes = compile_source(": sq dup * ; 5 sq")
        self.assertEqual(len(nodes), 3)


if __name__ == "__main__":
    unittest.main()
