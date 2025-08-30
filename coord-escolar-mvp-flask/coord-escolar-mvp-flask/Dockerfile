# syntax=docker/dockerfile:1
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1     PYTHONUNBUFFERED=1

WORKDIR /app

RUN apt-get update && apt-get install -y build-essential curl libpq-dev gcc gnupg     && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN mkdir -p /app/uploads
VOLUME ["/app/uploads"]

EXPOSE 5000

ENV FLASK_APP=app.py     FLASK_ENV=production     ENABLE_EASY_AUTH=0

CMD ["python", "app.py"]
