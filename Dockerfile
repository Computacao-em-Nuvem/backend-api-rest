# Imagem de produção para a API REST Flask + Gunicorn (Render Web Service)
FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Execução como usuário não-root por segurança (princípio do menor privilégio)
RUN useradd --create-home appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

# Quando RUN_MIGRATIONS=true (ex.: Render / Docker Compose), aplica migrações antes de subir o Gunicorn.
CMD ["sh", "-c", "if [ \"$RUN_MIGRATIONS\" = \"true\" ]; then flask --app app:app db upgrade; fi && exec gunicorn --bind 0.0.0.0:${PORT:-8000} --workers ${GUNICORN_WORKERS:-2} --threads ${GUNICORN_THREADS:-2} --timeout 60 app:app"]
