FROM python:3.12-slim

WORKDIR /srv/acc-manager

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

ENV ACC_CONFIG_DIR=/data/cfg
EXPOSE 8383

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8383"]