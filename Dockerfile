FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
COPY intelligence/requirements.txt intelligence/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt && useradd --system --create-home specimenflow
COPY manage.py .
COPY logistics logistics
COPY analytics analytics
COPY intelligence intelligence
USER specimenflow
CMD ["sh","-c","python manage.py migrate && python manage.py seed_demo && exec python -m uvicorn logistics.asgi:application --host 0.0.0.0 --port 8090"]
