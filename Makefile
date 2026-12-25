# Self-contained targets for this repository.
# Run from the repository root: make run

ROOT := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
VENV := $(ROOT)/.venv
PYTHON := $(VENV)/bin/python
PIP := $(VENV)/bin/pip
PYTEST := $(VENV)/bin/pytest
PORT ?= 8774
ARGS ?=

.DEFAULT_GOAL := help

.PHONY: help setup install test run package ui

help: ## Show available targets
	@printf '%s\n' \
	  'make run         Open the studio on port $(PORT)' \
	  'make setup       Create .venv and install dependencies' \
	  'make test        Run the test suite' \
	  'make ui          Build the Next.js studio' \
	  'make package     Build the package for this system'

setup: ## Create .venv and install dependencies
	@if [ ! -x "$(PYTHON)" ]; then python3 -m venv "$(VENV)"; fi
	@if ! "$(PYTHON)" -c "import raugen_audio_editing, pytest" >/dev/null 2>&1; then \
	  "$(PIP)" install -r "$(ROOT)/requirements.txt" && \
	  cd "$(ROOT)" && "$(PIP)" install -e ".[dev]"; \
	fi

install: setup

ui: ## Build the Next.js studio
	cd "$(ROOT)/studio" && npm install && npm run build

test: setup ## Run the test suite
	cd "$(ROOT)" && "$(PYTEST)"

run: setup ## Start the studio
	cd "$(ROOT)" && "$(PYTHON)" -m raugen_audio_editing --port "$(PORT)" $(ARGS)

package: setup ## Build the package for this system
	cd "$(ROOT)" && "$(PIP)" install -e ".[pack]" && "$(PYTHON)" packaging/build.py
