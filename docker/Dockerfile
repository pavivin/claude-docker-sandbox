FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
      bash ca-certificates curl git git-lfs jq ripgrep python3 python3-pip \
      python3-venv openssh-client make gcc g++ socat file \
    && rm -rf /var/lib/apt/lists/*
