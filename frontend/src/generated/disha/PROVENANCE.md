# OpenAPI client provenance

Generated with the official **OpenAPI Generator 7.28.0**, `typescript-fetch` generator, from the current FastAPI application schema at revision `ca0c37f8a1b32220d37467084043ce35fb1a2130`.

- Schema: 136 paths; SHA-256 `db1bbefee11bc50289f87290813c26cd7548820dee57d9846ee9e8f27d456996`.
- Generator JAR SHA-256 `5790e99b92fb0d3c423aebe524222fbb7b835e7088bafcc4f241f93f73845b00`.
- Isolated runtime: Temurin OpenJDK 21.0.13.1+2 JRE, used only for generation and not shipped with the app.
- Command:

```sh
java -jar openapi-generator-cli.jar generate \
  -i openapi.json -g typescript-fetch -o frontend/src/generated/disha \
  --additional-properties=supportsES6=true,npmName=@disha/api-client,npmVersion=1.0.0,withInterfaces=true
```

The generated client is a typed contract library. `src/saas/api.ts` is the deliberately narrow application adapter for the deployed `/api/model/*` edge routes, with local FastAPI development mappings. The application does not expose AWS credentials or mock a live response.

Generator warning: OpenAPI 3.1 support is beta in the upstream generator. Generated sources passed the application's TypeScript build. Re-run and review the generated diff whenever backend schemas change.
