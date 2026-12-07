PYTHON = python3
CONFIG = config.txt

.PHONY: all run debug test lint clean install validate-content balance inspect-content

all: run

run:
	$(PYTHON) main.py $(CONFIG)

debug:
	$(PYTHON) -m pdb main.py $(CONFIG)

test:
	$(PYTHON) -m unittest discover -s tests -v

install:
	$(PYTHON) -m pip install --upgrade build flake8 mypy pygame-ce

lint:
	flake8 .
	mypy . --warn-return-any --warn-unused-ignores --ignore-missing-imports --disallow-untyped-defs --check-untyped-defs

validate-content:
	$(PYTHON) -m tools.validate_content

balance:
	$(PYTHON) -m tools.balance

inspect-content:
	$(PYTHON) -m tools.content_inspector

clean:
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
	rm -rf .mypy_cache .pytest_cache build dist *.egg-info
