# Improvements and decisions

## Decisions

- **Repository name `tortoise-lang`.** `tortoise` alone collides with widely
  used projects (Tortoise ORM, TortoiseSVN, TortoiseGit); the suffix keeps the
  project name recognizable while staying searchable. If the repository is
  created under a different name, update the `git clone` URL in `README.md`.
- **Generated `out/` is committed.** `README.md` embeds `out/tree.png` and
  `out/hilbert.png`, and the demo table links rendered SVGs, so ignoring `out/`
  would leave broken images on GitHub. Cost: roughly 5 MB of generated files.
  Revisit if the repository size becomes a problem; move showcase images to
  `docs/` and ignore the rest.
- **English README.** The code, comments, and output are English, so the public
  front page matches the project's language.
- **No badges.** There is no CI pipeline yet, so any build/coverage badge would
  be decorative rather than truthful.

## Risks

- The README's clone URL assumes the repository is published as
  `dimassaa/tortoise-lang`. A different name leaves that command wrong until
  edited.
- Committed generated assets can drift from the current source; `make gallery`
  must be rerun after changing a demo or the renderer.

## Deferred

- GitHub Actions for tests and a published gallery via GitHub Pages.
- `pyproject.toml` so the CLI can be installed with `pipx`/`pip` instead of
  running `tortoise.py` from the checkout.
