FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_SERVER_ADDRESS=127.0.0.1 \
    STREAMLIT_SERVER_PORT=8501 \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false

RUN apt-get update && apt-get install -y --no-install-recommends nginx ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements-cloudrun.txt /app/requirements-cloudrun.txt
RUN pip install --no-cache-dir -r requirements-cloudrun.txt
COPY . /app
COPY nginx.conf /etc/nginx/nginx.conf
RUN chmod +x /app/start.sh && mkdir -p /tmp/nginx /var/log/nginx

EXPOSE 8080
CMD ["/app/start.sh"]
