FROM ghcr.io/mornyeapp/mornye-python:latest@sha256:da3c3d0975bdd59f3bf69dd787e7dc310111527b4a1a2c38be164345970f515b
USER root
RUN apt-get update \
    && apt-get install -y --no-install-recommends libchromaprint-tools=1.5.1-7 \
    && rm -rf /var/lib/apt/lists/*
USER mornye
COPY verify-fingerprint.py /tmp/verify-fingerprint.py
RUN PYTHONPATH=/app python3 /tmp/verify-fingerprint.py
COPY patch-share-labels.py verify-share-labels.py /tmp/
RUN python3 /tmp/patch-share-labels.py && PYTHONPATH=/app python3 /tmp/verify-share-labels.py
