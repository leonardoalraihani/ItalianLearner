# Italian B1 Vocabulary Web App (Django)

A lightweight Django web app to practice Italian B1 vocabulary with Dutch translations.

## Features
- 4 learning games: Flashcards, Typing Challenge, Multiple Choice, and Match Pairs
- Italian → Dutch and Dutch → Italian practice
- Instant answer checking
- Starter pool of 500 entries built from your provided words
- Simple JSON API endpoints for question and answer validation

## Local development
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py runserver
```
Open http://127.0.0.1:8000

## Deployment

### Gunicorn
```bash
pip install -r requirements.txt
python manage.py collectstatic --noinput
gunicorn italian_b1_project.wsgi:application --bind 0.0.0.0:${PORT:-8000} --workers 2
```

### Docker
```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN python manage.py collectstatic --noinput
CMD ["gunicorn", "italian_b1_project.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2"]
```

### Render / Railway / Fly.io
- Start command: `gunicorn italian_b1_project.wsgi:application --bind 0.0.0.0:$PORT`
- Run `python manage.py collectstatic --noinput` as a build step when required.

## API
- `GET /api/question?direction=it_to_nl|nl_to_it`
- `GET /api/question/mc?direction=it_to_nl|nl_to_it`
- `GET /api/question/match`
- `POST /api/check` with JSON `{ "given": "...", "expected": "..." }`
