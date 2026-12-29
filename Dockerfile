# Use an official Python runtime as a parent image
FROM python:3.11-slim

# Set the working directory in the container
WORKDIR /app

# Install nginx (reverse proxy in front of Streamlit)
RUN apt-get update \
    && apt-get install -y --no-install-recommends nginx \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first to leverage Docker caching
COPY requirements.txt .

# Install dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy the rest of your application code (including landing/)
COPY . .

# Reverse-proxy configuration and startup script
COPY nginx.conf /etc/nginx/nginx.conf
COPY start.sh /app/start.sh
RUN chmod +x /app/start.sh

# Expose port 8080 (nginx listens here; Streamlit runs on 8501 internally)
EXPOSE 8080

# Start Streamlit + nginx
CMD ["/app/start.sh"]
