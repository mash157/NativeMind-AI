# NativeMind Backend — Python 3.11.9 (Render production runtime)
FROM python:3.11.9-slim

WORKDIR /app

# Install system dependencies for PyMuPDF
RUN apt-get update && apt-get install -y --no-install-recommended \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Create data directory (for desktop mode)
RUN mkdir -p /app/data/documents

EXPOSE 8000

# Cloud mode: listen on $PORT (Render sets this)
# Desktop mode: defaults to 8000
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
