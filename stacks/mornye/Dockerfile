FROM ghcr.io/mornyeapp/mornye-python:latest@sha256:31953d26543dfe2d5b1a3aa015cf9e02b1aa1c465d5f910a978f2e0f0e6e06a9
USER root
RUN apt-get update \
    && apt-get install -y --no-install-recommends libchromaprint-tools=1.5.1-7 \
    && rm -rf /var/lib/apt/lists/*
USER mornye
COPY verify-fingerprint.py /tmp/verify-fingerprint.py
RUN PYTHONPATH=/app python3 /tmp/verify-fingerprint.py
COPY patch-share-labels.py verify-share-labels.py /tmp/
RUN python3 /tmp/patch-share-labels.py && PYTHONPATH=/app python3 /tmp/verify-share-labels.py
