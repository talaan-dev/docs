# Talaan documentation

The source of [talaan-dev.github.io/docs](https://talaan-dev.github.io/docs/), built with
[mdBook](https://rust-lang.github.io/mdBook/) and published to GitHub Pages on every push to `main`.

```sh
mdbook serve          # http://localhost:3000, rebuilds on save
mdbook build          # into book/
```

Pages live in [`src/`](src); [`src/SUMMARY.md`](src/SUMMARY.md) is the table of contents. Every
change to Talaan updates the pages it touches, the [changelog](src/reference/changelog.md) and,
for anything not fixed yet, the known-issues table in
[`src/about/where-we-are.md`](src/about/where-we-are.md) with a plan.

License: Apache-2.0
