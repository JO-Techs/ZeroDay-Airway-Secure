FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY requirements.lock.txt .
RUN pip install --no-cache-dir --requirement requirements.lock.txt
COPY . .

RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /app/private_media /app/staticfiles \
    && chown -R appuser:appuser /app/private_media /app/staticfiles
USER 10001:10001

EXPOSE 8000
CMD ["sh", "-c", "python manage.py collectstatic --noinput && exec gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 3 --access-logfile - --error-logfile -"]
