# VibeLoop website — build static prerendered site, run the zero-dependency Node server.
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
ENV NODE_OPTIONS=--max-old-space-size=640 npm_config_audit=false npm_config_fund=false
RUN npm ci --ignore-scripts
COPY . .
ARG VITE_SITE_URL=""
ARG VITE_DEPLOY_ENV=production
ARG VITE_API_BASE_URL=""
ARG VITE_ANNOUNCEMENT=""
ARG VITE_ANNOUNCEMENT_HREF=""
ARG VITE_ANALYTICS_ENDPOINT=""
ARG VITE_WEB_APP_URL=""
ENV VITE_SITE_URL=$VITE_SITE_URL VITE_DEPLOY_ENV=$VITE_DEPLOY_ENV VITE_API_BASE_URL=$VITE_API_BASE_URL \
    VITE_ANNOUNCEMENT=$VITE_ANNOUNCEMENT VITE_ANNOUNCEMENT_HREF=$VITE_ANNOUNCEMENT_HREF VITE_ANALYTICS_ENDPOINT=$VITE_ANALYTICS_ENDPOINT VITE_WEB_APP_URL=$VITE_WEB_APP_URL
RUN npm run build

FROM node:22-alpine
ENV NODE_ENV=production PORT=8080 HOST=0.0.0.0 DIST_DIR=/app/dist DATA_DIR=/data TRUST_PROXY=1
WORKDIR /app
COPY --from=build /app/dist ./dist
COPY server ./server
RUN mkdir -p /data && chown node:node /data
USER node
VOLUME ["/data"]
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s CMD wget -qO- http://127.0.0.1:8080/healthz || exit 1
CMD ["node", "server/index.mjs"]
