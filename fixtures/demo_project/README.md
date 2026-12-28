# billing-service

Small demo repository used as the DevInsight ingestion fixture.

## Layout

- `billing/` — Python package with models, tax rules and an HTTP API.
- `web/` — vanilla JavaScript front end.
- `config/` — configuration documents.

## Notes

Everything here is static sample source. It is parsed with `ast` and
Tree-sitter; nothing is executed.
