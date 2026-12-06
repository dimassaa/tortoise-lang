import unittest

from tortoise.engine import render
from tortoise.svg import to_svg


class TestSvg(unittest.TestCase):
    def test_square_is_flipped_and_framed(self):
        drawing = render(
            '"#101010" background "#ff0000" color 2 width '
            "4 repeat 10 fd 90 lt end"
        )
        svg = to_svg(drawing, title="Square")
        self.assertIn("<title>Square</title>", svg)
        self.assertIn('fill="#101010"', svg)
        self.assertIn('stroke="#ff0000"', svg)
        self.assertIn('stroke-width="2"', svg)
        # The square spans y=0..10 in turtle space, so SVG y runs from 0 to -10.
        self.assertIn("viewBox=", svg)
        self.assertIn("L10 0", svg)
        self.assertIn("L10 -10", svg)
        self.assertIn("L0 -10", svg)

    def test_fill_emits_closed_path(self):
        drawing = render("3 repeat 10 fd 120 lt end fill")
        svg = to_svg(drawing)
        self.assertIn("Z", svg)
        self.assertIn('fill="#1f2933"', svg)

    def test_empty_drawing_is_valid(self):
        drawing = render("")
        svg = to_svg(drawing)
        self.assertTrue(svg.startswith("<svg"))
        self.assertTrue(svg.endswith("</svg>"))
        self.assertIn("viewBox=", svg)

    def test_title_is_escaped(self):
        drawing = render("10 fd")
        svg = to_svg(drawing, title="<unsafe & title>")
        self.assertIn("&lt;unsafe &amp; title&gt;", svg)
        self.assertNotIn("<unsafe", svg)


if __name__ == "__main__":
    unittest.main()
