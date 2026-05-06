# syntax=docker/dockerfile:1

FROM node:22-alpine AS build

ARG NODE_ENV=production
ENV NODE_ENV=${NODE_ENV}

RUN apk add --no-cache \
  autoconf \
  automake \
  bash \
  build-base \
  gcc \
  git \
  libpng-dev \
  nasm \
  vips-dev \
  zlib-dev

WORKDIR /opt/app
COPY . .

RUN if [ ! -f package.json ]; then \
    echo "No Strapi project found in services/strapi."; \
    echo "Create one with: npx create-strapi@latest services/strapi"; \
    exit 1; \
  fi

RUN npm install -g node-gyp \
  && if [ -f package-lock.json ]; then npm ci; else npm install; fi

RUN npm run build

FROM node:22-alpine

ARG NODE_ENV=production
ENV NODE_ENV=${NODE_ENV}

RUN apk add --no-cache vips-dev

WORKDIR /opt/app
COPY --from=build /opt/app ./

ENV PATH=/opt/app/node_modules/.bin:$PATH

RUN chown -R node:node /opt/app
USER node

EXPOSE 1337
CMD ["npm", "run", "start"]
