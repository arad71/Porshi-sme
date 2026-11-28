# One container for the whole public site:
#   /            landing website (website/)
#   /app/        web application (Expo web build of app/)
#   /downloads/  Android APK (mounted from website/downloads at runtime)
#   /api/        proxied to the FastAPI container
# Build context is the repo root (see docker-compose.yml).
FROM node:22-alpine AS build
WORKDIR /src/app
COPY app/package.json app/package-lock.json ./
RUN npm ci
COPY app/ ./
ENV EXPO_PUBLIC_API_URL=/api
RUN npx expo export --platform web

FROM nginx:alpine
COPY web/nginx.conf /etc/nginx/conf.d/default.conf
COPY website/ /usr/share/nginx/html/
COPY --from=build /src/app/dist /usr/share/nginx/html/app
EXPOSE 80
