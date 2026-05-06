# Strapi CMS service

This directory is the build context used by the `strapi` service in the ERP MVP Compose stack.

Strapi requires a real project before the image can build. From the repository root, scaffold or copy your Strapi project into this directory, then build the tenant stack.

```sh
npx create-strapi@latest strapi-tmp
cp -R strapi-tmp/. services/strapi/
rm -rf strapi-tmp
```

Keep the generated project files here, including `package.json`, `src/`, `config/`, and `public/`. The Compose stack injects database and secret settings through environment variables, so do not commit production `.env` files.

Use npm for the scaffolded project. The provided Dockerfile runs `npm install` or `npm ci`, then `npm run build` and `npm run start`.
