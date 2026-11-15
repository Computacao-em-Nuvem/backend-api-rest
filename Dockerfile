# Dockerfile planejado para a API Flask (PEI 1)
FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# O arquivo será utilizado quando requirements.txt e a aplicação Flask
# forem adicionados na etapa de implementação.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Execução sem root quando a aplicação estiver implementada.
RUN useradd --create-home appuser
USER appuser

EXPOSE 8000

# O módulo final poderá ser app:app ou app:create_app(), conforme a estrutura adotada.
CMD ["sh", "-c", "gunicorn --bind 0.0.0.0:${PORT:-8000} app:app"]
