FROM docker.io/python:3.13-slim-bookworm@sha256:ed86c82274b3c69b52fb5820f358f0bd7df0b603332063cb5c6e32bd220c3e6e
WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir --require-hashes -r requirements.txt \
    && mkdir /data && chown 65534:65534 /data
COPY server.py panel.py /app/
USER 65534:65534
ENV PYTHONDONTWRITEBYTECODE=1 HOME=/data
ENTRYPOINT ["python3", "-B", "/app/server.py"]
