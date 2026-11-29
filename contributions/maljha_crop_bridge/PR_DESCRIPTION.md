## PR title
feat(integration): add optional crop manifest bridge for MolScout Stage 3

This adds a standalone, opt-in `contributions/maljha_crop_bridge/` directory with a tested CSV-to-JSONL converter. It enables our three-reader MolScout stage to reuse an existing detection crop list without altering MolCensus's inference or benchmarks. Explicit column mapping avoids assumptions about your existing output CSV format. Tests use synthetic rows only.

Smoke test: `cd contributions/maljha_crop_bridge && python -m unittest discover -v -p 'test_*.py'`.

Questions: Which CSV/JSONL output is the supported crop manifest? Is `page` zero- or one-based? Are boxes pixels or PDF points? We can wire the bridge into your pipeline after confirming these.
