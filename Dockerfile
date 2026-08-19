FROM python:3.12-slim
 
WORKDIR /app
 
# Install uv for fast, reproducible dependency installs
RUN pip install --no-cache-dir uv
 
# Copy dependency files first (Docker layer caching — only reinstalls deps
# when requirements change, not on every code change)
COPY pyproject.toml requirements.txt ./
RUN uv pip install --system --no-cache -r requirements.txt
 
# Copy the rest of the application
COPY . .
 
# Force unbuffered stdout/stderr so print() statements appear in logs immediately
ENV PYTHONUNBUFFERED=1
 
# The bot uses Socket Mode (outbound websocket connection to Slack),
# so no port needs to be exposed — it doesn't receive inbound HTTP traffic.
CMD ["python", "src/slack/bot.py"]
 