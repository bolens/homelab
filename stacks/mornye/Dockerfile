FROM ghcr.io/mornyeapp/mornye-python:latest@sha256:f228f25073610001225bf0128d22b6f406ab8f9312bee3d3f2c92f9ab65765e7
USER root
RUN apt-get update \
    && apt-get install -y --no-install-recommends libchromaprint-tools=1.5.1-7 \
    && rm -rf /var/lib/apt/lists/*
USER mornye
COPY verify-fingerprint.py /tmp/verify-fingerprint.py
RUN PYTHONPATH=/app python3 /tmp/verify-fingerprint.py
COPY patch-share-labels.py verify-share-labels.py /tmp/
RUN python3 /tmp/patch-share-labels.py && PYTHONPATH=/app python3 /tmp/verify-share-labels.py
