// Goog Brief — static assets Worker entrypoint.
// Assets in ../public are served by the ASSETS binding (see wrangler.toml);
// this script only handles requests that match no asset.
export default {
  async fetch(request, env) {
    // Google Search Console HTML-file verification must be served verbatim at
    // this exact .html URL (assets html_handling would 307-redirect it).
    // wrangler.toml sets run_worker_first for this path.
    const path = new URL(request.url).pathname;
    if (path === "/google2fea198a49d14b64.html") {
      return new Response("google-site-verification: google2fea198a49d14b64.html\n", {
        headers: { "content-type": "text/html; charset=utf-8" },
      });
    }
    if (env.ASSETS) return env.ASSETS.fetch(request);
    return new Response("Goog Brief", { status: 404 });
  },
};
