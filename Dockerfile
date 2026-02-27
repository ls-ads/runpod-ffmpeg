# Final stage: RunPod Serverless Environment
FROM nvidia/cuda:12.1.0-runtime-ubuntu22.04

# Avoid prompts from apt
ENV DEBIAN_FRONTEND=noninteractive

# Install dependencies: ffmpeg, python, pip, etc.
RUN apt-get update && apt-get install -y \
    ffmpeg \
    python3 \
    python3-pip \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy the compiled ffmpeg-serve binary from the official release image
COPY --from=ghcr.io/ls-ads/ffmpeg-serve/cli:v0.1.0 /app/ffmpeg-serve /app/ffmpeg-serve

# Copy python handler and requirements
COPY requirements.txt .
RUN pip3 install --no-cache-dir -r requirements.txt

COPY handler.py .

# Set permissions
RUN chmod +x /app/ffmpeg-serve

# Set labels
LABEL org.opencontainers.image.source="https://github.com/ls-ads/runpod-ffmpeg"
LABEL org.opencontainers.image.description="RunPod serverless worker for FFmpeg"
LABEL org.opencontainers.image.title="runpod-ffmpeg"

# Start the handler
CMD ["python3", "-u", "handler.py"]
