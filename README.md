# crypto-desk

Paper-only Coinbase screening desk. Runs the scan, the 5-minute grader and the weekly
universe diff on GitHub's runners so they survive the Mac being asleep or off.

Rules live in `config.json` and are frozen except for bug fixes. The ledger is `paper/trades.jsonl`.
Notes are written to `notes/` and mirrored into an Obsidian vault on the Mac.

Not investment advice. No exchange credentials — public market data only.
