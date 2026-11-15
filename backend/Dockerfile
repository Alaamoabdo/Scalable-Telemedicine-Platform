FROM python:3.12-slim

WORKDIR /app

# نسطب المكتبات الأول عشان Docker يعمل cache لو requirements ما اتغيرتش
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .

EXPOSE 5000

# worker واحد + threads: عشان metrics بتاعة Prometheus تشتغل صح
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "1", "--threads", "4", "app:app"]