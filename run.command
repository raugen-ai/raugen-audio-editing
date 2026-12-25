#!/bin/bash
cd "$(dirname "$0")" || exit 1
if ! command -v python3 >/dev/null 2>&1; then
  echo "Install Python 3.11 or later from https://www.python.org/downloads/ and open this file again."
  read -r -p "Press Return to close."
  exit 1
fi
python3 run.py "$@"
status=$?
if [ "$status" -ne 0 ]; then
  echo
  read -r -p "Press Return to close."
fi
exit "$status"
