FROM python:3.10-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements
COPY pyproject.toml /app/

# Install Python dependencies
RUN pip install --no-cache-dir -e .

# Copy application
COPY src/ /app/src/

# Health check endpoint
EXPOSE 5000

# Run the bridge
CMD ["python", "-m", "src.bridge"]

