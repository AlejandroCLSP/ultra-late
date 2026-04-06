# =============================================================
# exam-platform backend — Dockerfile
# Python 3.12-slim base
# =============================================================
FROM python:3.12-slim

# System dependencies for pdfplumber / PyMuPDF
RUN apt-get update && apt-get install -y --no-install-recommends \
    libmupdf-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python dependencies first (layer cache)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Create data directories expected at runtime
RUN mkdir -p /exam-platform-data /data

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
