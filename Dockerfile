FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends git curl ca-certificates binutils file qemu-user-static nginx tigervnc-standalone-server fluxbox novnc websockify xdotool scrot xterm x11-apps x11-xserver-utils pcmanfm mousepad procps && rm -rf /var/lib/apt/lists/*
COPY . /app
ENV DISPLAY=:99
ENV PORT=8787
EXPOSE 8787
CMD ["sh", "-c", "python3 cloud_mcp_server.py"]
