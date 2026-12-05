# Web app image. Build context is the repo root (npm workspaces):
#   docker compose -f infra/docker-compose.yml up -d --build
FROM node:22-slim
WORKDIR /repo
ENV NEXT_TELEMETRY_DISABLED=1

COPY package.json package-lock.json ./
COPY apps/web/package.json apps/web/
RUN npm ci --workspace apps/web --include-workspace-root

COPY apps/web apps/web

# NEXT_PUBLIC_* values are inlined into the browser bundle at build time.
ARG NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
ARG NEXT_PUBLIC_SITE_URL=http://localhost:3000
ARG NEXT_PUBLIC_APP_ENV=development
ARG NEXT_PUBLIC_GA_MEASUREMENT_ID=
ARG NEXT_PUBLIC_META_PIXEL_ID=
ARG NEXT_PUBLIC_ENABLE_3D=true
ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL NEXT_PUBLIC_SITE_URL=$NEXT_PUBLIC_SITE_URL NEXT_PUBLIC_APP_ENV=$NEXT_PUBLIC_APP_ENV NEXT_PUBLIC_GA_MEASUREMENT_ID=$NEXT_PUBLIC_GA_MEASUREMENT_ID NEXT_PUBLIC_META_PIXEL_ID=$NEXT_PUBLIC_META_PIXEL_ID NEXT_PUBLIC_ENABLE_3D=$NEXT_PUBLIC_ENABLE_3D
# The API is not reachable while the image builds, so pages are prerendered empty ("fail soft")
# and docker-entrypoint.mjs refreshes them from the API as soon as the container starts.
RUN npm run build -w apps/web

ENV NODE_ENV=production PORT=3000 HOSTNAME=0.0.0.0
WORKDIR /repo/apps/web
EXPOSE 3000
CMD ["node", "docker-entrypoint.mjs"]
