FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY ai_client.py bot.py config.py mcp_client.py commands-bot.config ./
COPY handlers/ ./handlers/

USER 10001:10001
CMD ["python", "bot.py"]
