FROM docker.io/python:3.13-slim-bookworm@sha256:ed86c82274b3c69b52fb5820f358f0bd7df0b603332063cb5c6e32bd220c3e6e
RUN apt-get update && apt-get install -y --no-install-recommends openjdk-17-jre-headless libservice-wrapper-java service-wrapper \
    && rm -rf /var/lib/apt/lists/*
ADD --checksum=sha256:0dda10df155be6eac88a6124c060e9a21ab9a85b346d034e382a6f65c75bb4d4 https://github.com/hyphanet/fred/releases/download/build01507/freenet_0.7.5+1507-1_amd64.deb /tmp/hyphanet.deb
RUN dpkg-deb -x /tmp/hyphanet.deb /tmp/hyphanet \
    && cp -a /tmp/hyphanet/usr/share/java/. /usr/share/java/ \
    && mkdir /app /data \
    && cp /tmp/hyphanet/usr/share/freenet/seednodes.fref /app/seednodes.fref \
    && chown 65534:65534 /data \
    && rm -rf /tmp/hyphanet /tmp/hyphanet.deb
COPY start.py freenet.ini.example /app/
USER 65534:65534
WORKDIR /data
ENV HOME=/data PYTHONDONTWRITEBYTECODE=1
ENTRYPOINT ["python3", "-B", "/app/start.py"]
