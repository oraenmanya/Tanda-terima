FROM python:3.12-slim

WORKDIR /app
COPY server.py index.html ./

RUN mkdir -p /data
VOLUME ["/data"]
EXPOSE 4173

CMD ["python", "server.py", "--host", "0.0.0.0", "--port", "4173", "--database", "/data/riwayat.sqlite3"]
