# Generate the root project from the template

New projects are generated with Copier, but the reference project should also
stay a real, runnable package that single pieces can be copied from. Maintaining
both by hand would let them drift apart, so conventions are edited only in
`template/`, and the project at the repository root is generated from it with
every option switched on. A Pixi task fails if the two differ; repository-only
files such as `GLOSSARY.md` and `docs/adr/` are exempt.

## Considered Options

- **Separate template repository**: rejected because every change would have to
  be made twice.
- **Template only, no runnable root**: rejected because a project full of
  placeholders can be neither run nor copied from directly.

## Consequences

Editing a generated file at the root is always wrong, even when it looks like
the obvious place: the change belongs in `template/`.
