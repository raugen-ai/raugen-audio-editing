# Self-contained targets for this repository.
# Run from the repository root: make install, make test, make run, make package.

ROOT := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
VENV := $(ROOT)/.venv
PYTHON := $(VENV)/bin/python
PIP := $(VENV)/bin/pip
PYTEST := $(VENV)/bin/pytest

.DEFAULT_GOAL := help

.PHONY: help install test run package ui

help: ## Show available targets
	@echo "make install     Create .venv and install dependencies"
	@echo "make ui          Build the Next.js studio"
	@echo "make test        Run the test suite"
	@echo "make run         Start the studio"
	@echo "make package     Build the package for this system"

install: ## Create .venv and install dependencies
	python3 -m venv "$(VENV)"
	"$(PIP)" install -r "$(ROOT)/requirements.txt"
	cd "$(ROOT)" && "$(PIP)" install -e ".[dev]"

ui: ## Build the Next.js studio
	cd "$(ROOT)/studio" && npm install && npm run build

test: ## Run the test suite
	@test -x "$(PYTEST)" || { echo "Run make install first."; exit 1; }
	cd "$(ROOT)" && "$(PYTEST)"

run: ## Start the studio
	@test -x "$(PYTHON)" || { echo "Run make install first."; exit 1; }
	cd "$(ROOT)" && "$(PYTHON)" -m raugen_audio_editing

package: ## Build the package for this system
	@test -x "$(PYTHON)" || { echo "Run make install first."; exit 1; }
	cd "$(ROOT)" && "$(PIP)" install -e ".[pack]" && "$(PYTHON)" packaging/build.py
