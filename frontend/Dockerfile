# Image du frontend React.
# Cible "development" : serveur Vite avec rechargement à chaud (code monté en volume).
# Cible "production"  : build statique servi par Nginx.

FROM node:24-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

FROM deps AS development
COPY . .
EXPOSE 5173
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]

FROM deps AS build
COPY . .
# Les variables VITE_* sont intégrées au build : à fournir au moment de la construction.
ARG VITE_API_BASE_URL
ARG VITE_PLATFORM_NAME="Artimets"
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL VITE_PLATFORM_NAME=$VITE_PLATFORM_NAME
RUN npm run build

FROM nginx:1.27-alpine AS production
COPY nginx/spa.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
