#!/usr/bin/env bash
set -e
if [ ! -d .venv ]; then python3 -m venv .venv; fi
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
if [ ! -f .env ]; then cp .env.example .env; fi
printf '\nDependencies installed. Start MySQL with: docker compose up -d mysql\nThen run: python manage.py migrate\nThen: python manage.py createsuperuser\nThen: python manage.py runserver\n'
