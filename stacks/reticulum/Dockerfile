FROM docker.io/python:3.15-slim-bookworm@sha256:703fe652e2a2e47adbeaad9e7513221004a80f013c7c2e01a5ddccf2854c43cc
WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir --require-hashes -r requirements.txt \
    && mkdir /data && chown 65534:65534 /data
COPY server.py panel.py /app/
USER 65534:65534
ENV PYTHONDONTWRITEBYTECODE=1 HOME=/data
ENTRYPOINT ["python3", "-B", "/app/server.py"]
