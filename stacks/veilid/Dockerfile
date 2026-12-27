FROM docker.io/python:3.13-slim-bookworm@sha256:ed86c82274b3c69b52fb5820f358f0bd7df0b603332063cb5c6e32bd220c3e6e
WORKDIR /app
ADD --checksum=sha256:60fa8f18c5257147936fe50338ca6828c3cda11aa381e36a9d8e8f9465b176b8 https://packages.veilid.net/apt/pool/stable/main/veilid-server-0.5.8_amd64.deb /tmp/veilid.deb
RUN dpkg-deb -x /tmp/veilid.deb /tmp/veilid \
    && cp /tmp/veilid/usr/bin/veilid-server /usr/local/bin/veilid-server \
    && rm -rf /tmp/veilid /tmp/veilid.deb \
    && mkdir /data && chown 65534:65534 /data
COPY server.py panel.py veilid-server.conf.example /app/
USER 65534:65534
ENV PYTHONDONTWRITEBYTECODE=1 HOME=/data
ENTRYPOINT ["python3", "-B", "/app/server.py"]
