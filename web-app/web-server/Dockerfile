# Modifications Copyright 2026 UT-Battelle, LLC
# SPDX-License-Identifier: Apache-2.0

FROM node:20.17.0-alpine AS base
# arguments
ARG HTTP_PROXY
ARG HTTPS_PROXY
ARG NO_PROXY

ENV HTTP_PROXY=${HTTP_PROXY}
ENV HTTPS_PROXY=${HTTPS_PROXY}
ENV NO_PROXY=${NO_PROXY}

# build output type
ENV BUILD_OUTPUT=standalone

# prisma engines are downloaded by `prisma generate` (binaryTargets in prisma/schema.prisma)
# may be necessary for proxy with self signed cert
RUN npm config set strict-ssl false

# Disable SSL verification for apk (necessary for proxy with self-signed cert)
RUN echo "http://dl-cdn.alpinelinux.org/alpine/v3.20/main" > /etc/apk/repositories && \
    echo "http://dl-cdn.alpinelinux.org/alpine/v3.20/community" >> /etc/apk/repositories

# curl: healthcheck and starting services; openssl: required by the Prisma engines on Alpine
RUN apk add --no-cache curl openssl

# setup yarn
RUN corepack enable
RUN yarn config set proxy $HTTP_PROXY
RUN yarn config set https-proxy $HTTPS_PROXY
RUN yarn config set no-proxy $NO_PROXY
RUN yarn config set "strict-ssl" false

# Install dependencies only when needed
FROM base AS deps
# Check https://github.com/nodejs/docker-node/tree/b4117f9333da4138b03a546ec926ef50a31506c3#nodealpine to understand why libc6-compat might be needed.
RUN apk add --no-cache libc6-compat
WORKDIR /app

# Copy local dependencies
COPY modules ./modules
# Install dependencies based on the preferred package manager
COPY package.json yarn.lock .yarnrc.yml ./
RUN yarn install

# Rebuild the source code only when needed
FROM base AS builder
# Build-time only (not stored in the image): set NODE_TLS_REJECT_UNAUTHORIZED=0 in web-app/.env when a TLS-intercepting
# proxy blocks the Prisma engine download during `yarn compile`.
ARG NODE_TLS_REJECT_UNAUTHORIZED
WORKDIR /app
COPY --from=deps /app/node_modules/ ./node_modules/
COPY . .

# Next.js collects completely anonymous telemetry data about general usage.
# Learn more here: https://nextjs.org/telemetry
# Uncomment the following line in case you want to disable telemetry during the build.
ENV NEXT_TELEMETRY_DISABLED 1

# build environment
ENV LOG_TRANSPORTS=console

# compile and build the application
RUN yarn compile
# RUN yarn build
RUN NODE_OPTIONS="--max-old-space-size=4096" yarn build

# If using npm comment out above and use below instead
# RUN npm run build

# Production image, copy all the files and run next
FROM base AS runner
WORKDIR /app

ENV NODE_ENV production
# Uncomment the following line in case you want to disable telemetry during runtime.
ENV NEXT_TELEMETRY_DISABLED 1

COPY --from=builder /app/public ./public

# Set the correct permission for prerender cache
RUN mkdir .next

# Automatically leverage output traces to reduce image size
# https://nextjs.org/docs/advanced-features/output-file-tracing
COPY --from=builder /app/.next/standalone ./
COPY --from=builder /app/.next/static ./.next/static

EXPOSE 3000
ENV PORT 3000
# set hostname to localhost
ENV HOSTNAME "0.0.0.0"

# server.js is created by next build from the standalone output
# https://nextjs.org/docs/pages/api-reference/next-config-js/output
CMD ["node", "server.js"]
