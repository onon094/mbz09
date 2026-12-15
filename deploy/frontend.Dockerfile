# 生产前端镜像：Node 构建 + Nginx 提供静态文件并反向代理 /api/。
FROM node:20-alpine AS build

WORKDIR /app

ARG NPM_REGISTRY=https://registry.npmmirror.com
ARG ADMIN_URL

COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --registry="$NPM_REGISTRY"

COPY frontend/ ./
RUN VITE_ADMIN_PORTAL_URL="$ADMIN_URL" VITE_API_MODE=real npm run build

FROM nginx:1.27-alpine

COPY deploy/nginx.prod.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 80 5180
