#!/usr/bin/env bash
set -euo pipefail

python3 -m ruff check overmind_registry tests
python3 -m overmind_registry.validate --strict-tests
python3 -m overmind_registry.cli test
python3 -m pytest
