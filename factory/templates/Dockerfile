FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends git less \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
RUN git init -q . \
    && git remote add origin https://github.com/pallets/click.git \
    && git fetch -q --depth 1 origin @@BASE@@ \
    && git checkout -q FETCH_HEAD

RUN pip install --no-cache-dir -e . pytest
