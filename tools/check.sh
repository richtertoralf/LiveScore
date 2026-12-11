#!/usr/bin/env bash
# Prüfbefehl des Repositorys: alle Unit-Tests, auch in einer frischen Kopie.
# Python: $PYTHON, sonst .venv/bin/python. Fehlt die .venv, wird sie mit
# python3 angelegt und requirements-dev.txt installiert (benötigt PyPI).
# Eine vorhandene .venv bleibt unverändert. Browser- und Betriebsprüfungen
# (tests/*_smoke.py) gehören nicht dazu; siehe docs/DEVELOPMENT.md.
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ -n "${PYTHON:-}" ]]; then
  py="$PYTHON"
else
  if [[ ! -x .venv/bin/python ]]; then
    python3 -m venv .venv
    .venv/bin/python -m pip install --quiet -r requirements-dev.txt
  fi
  py=.venv/bin/python
fi
"$py" --version
"$py" -m unittest discover -s tests -v "$@"
