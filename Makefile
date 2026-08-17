.PHONY: dry-run example test

# Print the assembled prompt for the sample notes, no API call, no network.
dry-run:
	python3 scribe.py examples/riverside-depot/notes-raw.md --org your-org.md.example --dry-run

# Draft the sample record for real (needs ANTHROPIC_API_KEY in .env or the environment).
example:
	python3 scribe.py examples/riverside-depot/notes-raw.md --org your-org.md.example --out examples/riverside-depot/record.md

# Run the test suite (no network calls).
test:
	pytest -q
