FROM node:20-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

FROM node:20-alpine AS build
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY . .
ENV NEXT_TELEMETRY_DISABLED=1
RUN npm run build

FROM node:20-alpine AS run
WORKDIR /app
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 PORT=3000 HOSTNAME=0.0.0.0
RUN addgroup -S -g 10001 rootline && adduser -S -u 10001 -G rootline rootline
COPY --from=build --chown=rootline:rootline /app/.next/standalone ./
COPY --from=build --chown=rootline:rootline /app/.next/static ./.next/static
COPY --from=build --chown=rootline:rootline /app/public ./public
USER rootline
EXPOSE 3000
CMD ["node", "server.js"]
