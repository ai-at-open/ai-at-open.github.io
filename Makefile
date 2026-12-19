POSTS := 'content/posts/*.md'

.PHONY: build lint check

build:
	python3 -B scripts/build.py

lint:
	npx --yes markdownlint-cli2@0.25.0 README.md $(POSTS)

check: lint
	python3 -B scripts/build.py --check
	python3 -B -m unittest discover -s tests -v
