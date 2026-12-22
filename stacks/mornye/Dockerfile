FROM ghcr.io/mornyeapp/mornye-python:latest@sha256:f1f479b6d128c3497b79636ea2fbea9c5f45f62e40c3b1202e83b8ca0a9e8bfa
USER root
RUN apt-get update \
    && apt-get install -y --no-install-recommends libchromaprint-tools=1.5.1-7 \
    && rm -rf /var/lib/apt/lists/*
USER mornye
COPY verify-fingerprint.py /tmp/verify-fingerprint.py
RUN PYTHONPATH=/app python3 /tmp/verify-fingerprint.py
COPY patch-share-labels.py verify-share-labels.py /tmp/
RUN python3 /tmp/patch-share-labels.py && PYTHONPATH=/app python3 /tmp/verify-share-labels.py
