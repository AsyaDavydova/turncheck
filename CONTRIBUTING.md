# Contributing

Keep fixtures reproducible and small. Do not submit private recordings, client
logs, account identifiers, secrets, or copyrighted materials without an
appropriate license. A contribution with audio must describe its source,
license, consent, sample rate, and known limitations. Synthetic fixtures must
be labeled as synthetic. Never report a mocked score as real-agent performance.

Run `python -m unittest discover -s tests -v` before suggesting a change.
Changes to scoring rules should add tests that fail under the old behavior.
