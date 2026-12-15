// Goog Brief — static assets Worker entrypoint.
// Assets in ../public are served by the ASSETS binding (see wrangler.toml);
// this script only handles requests that match no asset.
export default {
  async fetch(request, env) {
    if (env.ASSETS) return env.ASSETS.fetch(request);
    return new Response("Goog Brief", { status: 404 });
  },
};
