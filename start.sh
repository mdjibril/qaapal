#!/bin/sh
set -e

# Start Streamlit in the background; nginx is the foreground process.
streamlit run main.py \
    --server.port=8501 \
    --server.address=0.0.0.0 \
    --server.baseUrlPath=/app \
    --server.enableCORS=false \
    --server.enableXsrfProtection=false \
    --server.enableWebsocketCompression=false &

# Run nginx in the foreground.
exec nginx -g 'daemon off;'
