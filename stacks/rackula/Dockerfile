FROM ruby:4.0-slim@sha256:ccc3afdcf3fdf474e7faea6b82ee071e5744c1c045bbf126cc9ecd407f8ce0df AS build

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential \
    && gem install --no-document rackula --version 1.4.1 \
    && rm -rf /var/lib/apt/lists/*

FROM ruby:4.0-slim@sha256:ccc3afdcf3fdf474e7faea6b82ee071e5744c1c045bbf126cc9ecd407f8ce0df

COPY --from=build /usr/local/bundle /usr/local/bundle

ENTRYPOINT ["rackula"]
