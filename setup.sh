#!/usr/bin/env bash
# WaxJet Studio kurulumu
set -e
cd "$(dirname "$0")"
python3 -m venv .venv
. .venv/bin/activate
pip install -U pip
pip install -r requirements.txt
python -m pytest -q tests
echo "Hazır. Kullanım: . .venv/bin/activate && python -m waxjet_studio --help"
