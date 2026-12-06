# nim-cors-proxy — Breaking Circuits LLC
# docker build -t nim-cors-proxy .
# docker run -p 8765:8765 nim-cors-proxy

FROM python:3.11-slim

WORKDIR /app
COPY nim_proxy.py .

EXPOSE 8765

CMD ["python3", "nim_proxy.py", "--port", "$PORT", "--host", "0.0.0.0"]
