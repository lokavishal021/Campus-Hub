#!/usr/bin/env bash
set -euo pipefail

python -m pip install --upgrade pip
pip install -r backend/requirements.txt

if ! command -v npm >/dev/null 2>&1; then
  NODE_VERSION="v22.14.0"
  ARCH="$(uname -m)"
  if [ "$ARCH" = "aarch64" ] || [ "$ARCH" = "arm64" ]; then
    NODE_ARCH="arm64"
  else
    NODE_ARCH="x64"
  fi
  curl -fsSL "https://nodejs.org/dist/${NODE_VERSION}/node-${NODE_VERSION}-linux-${NODE_ARCH}.tar.xz" -o /tmp/node.tar.xz
  mkdir -p /tmp/nodejs
  tar -xJf /tmp/node.tar.xz -C /tmp/nodejs --strip-components=1
  export PATH="/tmp/nodejs/bin:$PATH"
fi

npm --prefix frontend ci
npm --prefix frontend run build
