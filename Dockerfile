# 1. Base Image: Debian-slim for C++ / PyTorch wheel compatibility
FROM python:3.11-slim AS base

# Security Hardening: Non-root user (Docker Expert best practice)
RUN addgroup --system appgroup && adduser --system --group appuser

# Install build essentials + weasyprint system dependencies (pango, glib, fontconfig)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpango-1.0-0 \
    libpangocairo-1.0-0 \
    libgdk-pixbuf-2.0-0 \
    libffi-dev \
    libcairo2 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# 2. Cache Heavy PyTorch Layer Separately (CPU-only = ~200MB vs ~3GB CUDA)
# This MUST come before requirements.txt to maximize Docker layer caching
RUN pip install --no-cache-dir torch>=2.2.0 --index-url https://download.pytorch.org/whl/cpu

# 3. Install Remaining Dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy full application source
COPY . .

# ==========================================
# Target: Development (Used by 'api' service)
# ==========================================
FROM base AS development

RUN chown -R appuser:appgroup /app
USER appuser

EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]

# ==========================================
# Target: Testing (Used by 'test-runner')
# ==========================================
FROM base AS testing

RUN pip install --no-cache-dir pytest pytest-asyncio pytest-cov httpx
RUN chown -R appuser:appgroup /app
USER appuser

CMD ["pytest"]
