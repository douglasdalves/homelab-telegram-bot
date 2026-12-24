FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ ./app/
ARG BUILD_SHA
RUN printf '%s\n' "$BUILD_SHA" > app/REVISION

USER 10001:10001
ENV BOT_HEALTHCHECK=1
HEALTHCHECK --interval=5s --timeout=3s --start-period=20s --retries=2 \
    CMD ["python", "-m", "app.health"]
CMD ["python", "-m", "app.bot"]
