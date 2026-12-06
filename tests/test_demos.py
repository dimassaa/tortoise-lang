import unittest
from pathlib import Path

from tortoise.engine import render

DEMOS = Path(__file__).resolve().parent.parent / "demos"


class TestDemos(unittest.TestCase):
    def test_every_demo_renders_something(self):
        files = sorted(DEMOS.glob("*.ft"))
        self.assertGreaterEqual(len(files), 5)
        for path in files:
            with self.subTest(demo=path.name):
                source = path.read_text(encoding="utf-8")
                drawing = render(source)
                self.assertGreater(len(drawing.items), 0, f"{path.name} is empty")

    def test_demos_are_deterministic(self):
        # Programs that use randomness must fix their own seed.
        for name in ("truchet.ft", "hilbert.ft", "tree.ft"):
            source = (DEMOS / name).read_text(encoding="utf-8")
            first = render(source)
            second = render(source)
            self.assertEqual(
                [len(item.points) if hasattr(item, "points") else 1 for item in first.items],
                [len(item.points) if hasattr(item, "points") else 1 for item in second.items],
            )


if __name__ == "__main__":
    unittest.main()
