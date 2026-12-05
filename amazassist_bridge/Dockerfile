
ARG BUILD_FROM
FROM $BUILD_FROM

# Audio decoding dependencies
RUN apk add --no-cache ffmpeg opus py3-pip

# Home Assistant WebSocket communication
RUN pip3 install --no-cache-dir --break-system-packages websocket-client

# Copy the AmazAssist Bridge application
COPY run.py /run.py

# Start Python with access to environment variables
# provided by Home Assistant Supervisor
CMD ["/command/with-contenv", "python3", "/run.py"]
