FROM docker.io/node:24-bookworm-slim@sha256:01d566e8d94d8c619591d78652babfccd3c6992a3dffa9ed5ab39e11cf6c70e9 AS web
WORKDIR /src
ADD --checksum=sha256:fb8e29159100f07502526c0e67f52e62ff4317f4da5db969d7c515f133fb041e https://codeload.github.com/radicle-dev/radicle-gui/tar.gz/1386f655576e2937c0c0c422dceccff894d77391 /tmp/gui.tar.gz
RUN tar -xzf /tmp/gui.tar.gz --strip-components=1 -C /src && rm /tmp/gui.tar.gz
RUN npm ci -w explorer --ignore-scripts
WORKDIR /src/explorer
RUN VITE_RUNTIME_CONFIG=true npm run build
FROM docker.io/python:3.13-slim-bookworm@sha256:ed86c82274b3c69b52fb5820f358f0bd7df0b603332063cb5c6e32bd220c3e6e
RUN apt-get update && apt-get install -y --no-install-recommends git openssh-client ca-certificates xz-utils \
    && rm -rf /var/lib/apt/lists/*
ADD --checksum=sha256:3d78e3ffc17f9e6eca7fcd3acc439f2252060532eb457cf17f2747fed4cc6751 https://files.radicle.dev/releases/1.10.3/radicle-1.10.3-x86_64-unknown-linux-musl.tar.xz /tmp/radicle.tar.xz
ADD --checksum=sha256:dd16f6f966e62fafee5a6547d1e31c8857c607c5d955380872c9e7a06500285f https://files.radicle.dev/releases/radicle-httpd/0.30.0/radicle-httpd-0.30.0-x86_64-unknown-linux-musl.tar.xz /tmp/httpd.tar.xz
RUN tar -xJf /tmp/radicle.tar.xz --strip-components=2 -C /usr/local/bin --wildcards '*/bin/*' \
    && tar -xJf /tmp/httpd.tar.xz --strip-components=2 -C /usr/local/bin --wildcards '*/bin/*' \
    && rm /tmp/radicle.tar.xz /tmp/httpd.tar.xz && mkdir /data /app && chown 65534:65534 /data
COPY --from=web /src/explorer/build /app/web
COPY server.py /app/server.py
USER 65534:65534
ENV RAD_HOME=/data HOME=/data PYTHONDONTWRITEBYTECODE=1
WORKDIR /data
ENTRYPOINT ["python3", "-B", "/app/server.py"]
