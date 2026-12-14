# free-apple-loops

A link-only list of free packs that are real Apple Loops, so they follow your tempo and key in Logic.
It is a small static page on GitHub Pages, and it never hosts or mirrors any loops.

Site: coming soon (the address will go here once GitHub Pages is on).

## Checking a pack

The checker reads a pack folder or zip and tells you how much of it is properly tagged. It uses only the Python standard library (3.12 or newer).

```sh
python3 -m tools.check_apple_loops <folder-or-zip>
```

It prints the YAML lines to paste into `loops.yaml`. See [CONTRIBUTING.md](CONTRIBUTING.md) for the options.

## Adding a pack

See [CONTRIBUTING.md](CONTRIBUTING.md).

Not affiliated with Apple. Apple Loops and Logic Pro are trademarks of Apple Inc.
