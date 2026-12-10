// Cloudflare Pages advanced-mode worker. Only "/" is routed here (see _routes.json).
// Old permalinks looked like /?id=<id>[&i=<industry>]. They now 301 to the clean story page /story/<slug>/
// (and /?i=<industry> to /industry/<industry>/). Everything else is served untouched from the static assets.
let idmap = null;
async function loadMap(env, url) {
  if (idmap) return idmap;
  try {
    const r = await env.ASSETS.fetch(new URL("/data/idmap.json", url));
    if (r.ok) idmap = await r.json();
  } catch (e) {}
  return idmap || {};
}
export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === "/" && (request.method === "GET" || request.method === "HEAD")) {
      const id = url.searchParams.get("id");
      const ind = url.searchParams.get("i");
      if (id) {
        const slug = (await loadMap(env, url))[id];
        if (slug) return Response.redirect(`${url.origin}/story/${slug}/`, 301);
        return Response.redirect(`${url.origin}/`, 301);
      }
      if (ind && /^[a-z0-9-]+$/.test(ind)) {
        const r = await env.ASSETS.fetch(new URL(`/industry/${ind}/`, url));
        if (r.ok) return Response.redirect(`${url.origin}/industry/${ind}/`, 301);
      }
    }
    return env.ASSETS.fetch(request);
  },
};
