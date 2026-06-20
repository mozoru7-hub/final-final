FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend ./backend
COPY telemetry ./telemetry

CMD ["python", "-m", "telemetry.producer"]
