#!/usr/bin/env bash
# Prüfbefehl des Repositorys: alle Unit-Tests, auch in einer frischen Kopie.
# Die Tests laufen immer mit .venv/bin/python, weil Status- und Deployment-Tests
# die .venv des Repositorys verwenden. Fehlt sie, wird sie mit $PYTHON (Standard
# python3) angelegt und requirements-dev.txt installiert (benötigt PyPI).
# Eine vorhandene .venv bleibt unverändert. Browser- und Betriebsprüfungen
# (tests/*_smoke.py) gehören nicht dazu; siehe docs/DEVELOPMENT.md.
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ ! -x .venv/bin/python ]]; then
  "${PYTHON:-python3}" -m venv .venv
  .venv/bin/python -m pip install --quiet -r requirements-dev.txt
fi
.venv/bin/python --version
.venv/bin/python -m unittest discover -s tests -v "$@"
