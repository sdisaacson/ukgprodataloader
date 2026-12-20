# UKG Extracts Console — SPA frontend: built with node, served by nginx.
# Built by the root compose.yaml (service "frontend"); not run standalone.
# The nginx container proxies /api, /metrics and /files-static to the
# "backend" service (see nginx.conf).

FROM docker.io/library/node:20-slim AS build
WORKDIR /app

# Dependencies first so code changes don't bust the layer cache.
COPY package.json package-lock.json ./
RUN npm ci

COPY . .
RUN npm run build

FROM docker.io/library/nginx:alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
# nginx's entrypoint runs /docker-entrypoint.d/*.sh before serving — this
# templates config.js from CLERK_PUBLISHABLE_KEY (see compose.yaml).
COPY --chmod=755 docker-entrypoint.sh /docker-entrypoint.d/40-template-config.sh
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
