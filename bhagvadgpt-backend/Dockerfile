# BhagvadGPT Backend - FastAPI + ChromaDB + Groq
# Multi-stage build: first builds the vector database, then runs the API

FROM python:3.11-slim AS base

# Set working directory
WORKDIR /app

# Install system dependencies needed by chromadb and sentence-transformers
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy and install Python dependencies first (for Docker layer caching)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application source code
COPY main.py .
COPY build_db.py .
COPY all_verses.json .
COPY verification/ ./verification/

# Build the ChromaDB vector database from the Gita verses
# This embeds all 700 verses into the local vector store
RUN python build_db.py

# Expose the API port
EXPOSE 8000

# Health check to verify the API is responding
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/v1/models')" || exit 1

# Run the FastAPI server
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
