FROM python:3.13-slim

ENV HANDOVER_HOST=0.0.0.0 \
    HANDOVER_DB=/data/handover.sqlite3 \
    PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
RUN mkdir /data && chown 10001:10001 /data
COPY server.py .
COPY public/ public/
USER 10001:10001
EXPOSE 8765
CMD ["python", "server.py"]
