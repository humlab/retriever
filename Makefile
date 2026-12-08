clean:
	@rm -rf .pytest_cache build dist .eggs *.egg-info
	@rm -rf .coverage coverage.xml htmlcov report.xml .tox
	@find . -type d -name '__pycache__' -exec rm -rf {} +
	@find . -type d -name '*pytest_cache*' -exec rm -rf {} +
	@find . -type d -name '.mypy_cache' -exec rm -rf {} +

coverage:
	@uv run -m pytest --cov=src --cov-branch --cov-report=xml --cov-report=html

format:
	@uv run ruff format src scripts tests

ruff:
	@uv run ruff check --fix --output-format concise src scripts tests

test:
	@uv run -m pytest

typing:
	@uv run mypy --strict src scripts tests


create_corpus:
	@uv run python scripts/prepare_retriever_corpus.py --zip-output data/input

annotate:
	@uv run python scripts/annotate_corpus.py data/processed

# Generates .claude/rules/ from .github/instructions/ (applyTo becomes paths). Edit the sources, never the generated files.
claude-rules:
	@python3 scripts/dev/sync_claude_rules.py

check-claude-rules:
	@python3 scripts/dev/sync_claude_rules.py --check

.PHONY: clean coverage format ruff test typing create_corpus annotate claude-rules check-claude-rules