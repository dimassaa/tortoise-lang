# Journal — Tortoise: a tiny stack language that draws

## 15:19 — Start
- Start time: 2026-12-06 15:19:44 (local).
- Directory: `/home/dimass/opencode/34/2` (empty, not a git repo).
- Constraints: 60 min, no subagents, no git init, local deps only, no questions.

## 15:21 — Project choice and scope
**What:** "Tortoise" — a tiny concatenative (stack-based) plotting language with a
turtle-graphics renderer to SVG, a set of demo programs (recursive fractals and
generative pieces), a CLI, a self-contained HTML gallery, and unit tests.

**Why:** A language is a compact, verifiable artifact with a real "wow" payoff:
a few hundred lines produce genuinely intricate vector art, and the demos are
proof the interpreter is not a toy. It is not a Scheme/Prolog interpreter, not a
raytracer, not an automaton or a map generator — it is a small language plus a
renderer.

**Definition of done:**
1. `python3 tortoise.py run demos/<name>.ft -o out/<name>.svg` works.
2. `python3 tortoise.py gallery` builds `out/index.html` with all demos.
3. Unit tests pass: `python3 -m unittest discover -s tests`.
4. README explains install/run/language; JOURNAL is honest about gaps.

**Assumption (autonomy):** the brief forbids questions, so the brainstorming /
grilling Q&A skills are skipped in favour of explicit decisions recorded here.
No external dependencies; Python 3 stdlib only.

## 15:22 — Toolchain
- Checking Python version, then building the interpreter core first.

## 15:24–15:40 — Core, demos, bugs, tests
- Built `tortoise/engine.py` (lexer, parser, interpreter), `tortoise/svg.py`,
  `tortoise/cli.py`, `tortoise.py`.
- First smoke square rendered; fixed postfix ordering in my own sample.
- Real bugs found and fixed:
  1. `w_lt` was defined twice (comparison `<` vs turtle left). Split into
     operator words with an alias table (`<`, `>`, `fd`, `pu`, `>r`, ...).
  2. Style changes created stale one-point strokes, so `width`/`color` could
     be ignored. Strokes now start lazily on the first move.
  3. `( ... )` comments broke on function-call prose like `F(n)`: the first
     `)` closed the comment, leaving a stray `)` that made the lexer loop
     forever. Comments now nest and stray characters raise an error.
  4. Hilbert demo had the leading/trailing turns attached to the wrong side of
     each recursive call; fixed and verified square 504x504.
  5. Dragon demo used the wrong recursion (flipped but not reversed turns);
     derived the correct mutual recursion `F(n)=F(n-1) R H(n-1)`,
     `H(n)=F(n-1) L H(n-1)`. Bounding-box aspect matches an independent
     reference simulation: 1.508 vs 1.508.
- Added return stack `>r r> r@`, `floor`, `round`, `1+`, `1-` while building
  the tree demo.
- 42 unit tests pass: `python3 -m unittest discover -s tests`.
- All 9 demos render; visually inspected PNGs via rsvg-convert.

## 15:40–15:45 — Gallery, documentation, extra piece, final verification
- Built the self-contained HTML gallery (`out/index.html`) with inline SVG and
  the source of every program; added per-demo SVG + PNG output.
- Wrote README (language reference, demos, architecture, limitations, sources),
  MIT LICENSE, Makefile, and the 11th demo `field.ft`.
- `field.ft` first failed to swirl because `sin`/`cos` take degrees and I fed
  them radians; rescaling x/y fixed it. It is now a gold-to-teal current field.
- Fixed gallery layout (flex cards) and made `--png` check the converter's exit
  code instead of trusting a possibly stale file.
- Visual QA: rendered every demo with `rsvg-convert` and inspected the PNGs;
  screenshotted the gallery with headless Firefox (`out/gallery.png`). This is
  how the wrong Hilbert/dragon recursions were caught, not just tests.

## Final verification (15:45)
Commands and results, run from the project root:
- `make clean && make gallery`
  -> `out/index.html` (11 pieces, 11 PNGs) in ~0.5 s.
- `make test`
  -> `Ran 42 tests ... OK` in ~0.4 s.
- `python3 tortoise.py check demos/dragon.ft` -> `syntax OK`.
- All 11 `demos/*.ft` render; `out/` has 11 SVGs, 11 PNGs, `index.html`, and
  the gallery screenshot.

## Status: complete for the agreed scope
**What works:** the language (lexer/parser/interpreter), SVG rendering with
strokes, fills and dots, seeded randomness, line-numbered errors, the return
stack, the CLI (`run`, `gallery`, `words`, `check`), the 11 demos, the
self-contained gallery, and the tests. No installation is needed beyond Python
3.10+; `rsvg-convert` is optional for PNGs.

**Known gaps (honest):**
- No variables/arrays/string ops/file I/O; recursion and the return stack are
  the only ways to hold intermediate values.
- `fill` is a flat solid colour, no holes/opacity.
- Arcs are sampled polylines (~2° per step).
- Call depth capped at 250, program at 3M interpreter nodes; neither is
  configurable from the CLI.
- Built-ins cannot be overridden by user definitions.
- No interactive browser editor; the language runs through the Python CLI.
- `out/gallery.png` is a manual Firefox screenshot, not rebuilt by `make`.
- The mandala petals are straight-sided kites, not curved petals (a deliberate
  simplification once the geometry worked).

## Decisions and assumptions
- Autonomy brief overrides the skill workflows that ask questions; the design
  decisions and rejected variants are recorded here instead of in a Q&A.
- Postfix syntax everywhere, including `repeat` (`4 repeat ... end`) and `arc`
  (`radius turn arc`). This is consistent but reads unusually at first.
- Mathematical turtle coordinates (y up) and an automatic tight viewBox; the
  SVG writer flips y. This keeps programs independent of canvas size.
- No git repository was initialized (per the brief). No subagents, no sudo, no
  global installs. `rsvg-convert` and headless Firefox were used read-only for
  visual QA and are not project dependencies.

## Sources and licences
- All source and demos are original, MIT (see LICENSE).
- Classical constructions: Hilbert L-system and Heighway dragon per standard
  rules (Wikipedia: "Hilbert curve", "Dragon curve"); Koch, Sierpinski
  arrowhead, phyllotaxis, Truchet tiles, moire rings, and the sine field are
  textbook/generative constructions.
- No data downloaded, no third-party Python package used or bundled.
- `rsvg-convert` (librsvg, LGPL) is invoked only for optional PNGs.
