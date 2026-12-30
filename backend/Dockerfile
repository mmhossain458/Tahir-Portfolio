FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY main.py accounts.py schema.sql worker.py formsubmit_queue.py contact_outbox_admin.py integration_check.py ./
RUN useradd -m appuser
USER appuser
CMD ["uvicorn","main:app","--host","0.0.0.0","--port","8000","--proxy-headers","--forwarded-allow-ips=172.29.10.2"]
