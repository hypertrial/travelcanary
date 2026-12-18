# syntax=docker/dockerfile:1.7@sha256:a57df69d0ea827fb7266491f2813635de6f17269be881f696fbfdf2d83dda33e
FROM ghcr.io/astral-sh/uv:0.8.22@sha256:9874eb7afe5ca16c363fe80b294fe700e460df29a55532bbfea234a0f12eddb1 AS uv
FROM node:24.19-bookworm-slim@sha256:a9f5f7c91a432850b2a8a7797adf5eadb6c733ceed61167806cee7ea7fbc29df AS dependencies
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1 UV_PYTHON_INSTALL_DIR=/opt/uv/python UV_PYTHON=3.12
RUN apt-get update && apt-get install -y --no-install-recommends build-essential ca-certificates curl git jq poppler-utils zstd python3 && rm -rf /var/lib/apt/lists/*
COPY --from=uv /uv /usr/local/bin/uv
COPY package.json package-lock.json ./
COPY tools/next-eslint-glob ./tools/next-eslint-glob
RUN npm ci --no-audit --no-fund
COPY pyproject.toml uv.lock .python-version ./
RUN uv python install 3.12 && uv sync --frozen --no-install-project
COPY scripts/lean-toolchain ./scripts/lean-toolchain
RUN scripts/lean-toolchain --install-only
FROM dependencies AS build
COPY . .
RUN scripts/lean-toolchain && npm run build
RUN mkdir /runtime && cp -a .next .venv node_modules public aviation proofs scripts bin docs src LICENSE .python-version PRODUCT_SPEC.md pyproject.toml uv.lock package.json next.config.ts tsconfig.json /runtime/

FROM build AS checks
RUN scripts/verify-fast

FROM node:24.19-bookworm-slim@sha256:a9f5f7c91a432850b2a8a7797adf5eadb6c733ceed61167806cee7ea7fbc29df AS runtime
WORKDIR /app
ARG TRAVELCANARY_REVISION=unversioned
ARG TRAVELCANARY_REPOSITORY=local
LABEL org.opencontainers.image.source="https://github.com/$TRAVELCANARY_REPOSITORY" org.opencontainers.image.revision="$TRAVELCANARY_REVISION"
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 TRAVELCANARY_DATA=/data TRAVELCANARY_PUBLIC=/data/public TRAVELCANARY_REVISION=$TRAVELCANARY_REVISION
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates git poppler-utils zstd && rm -rf /var/lib/apt/lists/* && mkdir -p /data/public && chown -R node:node /data
COPY --from=uv /uv /usr/local/bin/uv
COPY --from=build /opt/uv/python /opt/uv/python
COPY --from=build --chown=node:node /runtime /app
USER node
EXPOSE 3142
CMD ["node", "node_modules/next/dist/bin/next", "start", "-H", "0.0.0.0", "-p", "3142"]
