// Every /api/ request on token-commons.pages.dev goes to the Worker as it
// came in, with the visitor's address, so the Worker's limits still apply.
export function onRequest({ request, env }) {
  return env.API.fetch(request);
}
