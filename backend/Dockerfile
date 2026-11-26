FROM python:3.11-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
EXPOSE 8000 8501

# Default command runs the backend; docker-compose overrides it for the frontend.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
