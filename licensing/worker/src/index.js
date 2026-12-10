/**
 * Ecoline Studio license endpoint.
 *
 * It only hands back tokens that were already signed on your machine. It holds
 * no private key and makes no trust decisions: if someone reads every token in
 * the store, they learn each customer's expiry and nothing more. A token cannot
 * be forged here, because forging needs the Ed25519 private key that never
 * leaves your laptop.
 *
 * Routes
 *   GET /l/<licenseId>   -> { token, payload }         the app's refresh call
 *   GET /health          -> { ok: true }
 *
 * Storage: KV namespace LICENSES, one key per licenseId, value = the JSON that
 * licensing/out/<customerId>.json holds.
 */

const JSON_HEADERS = {
  'content-type': 'application/json; charset=utf-8',
  // The app must see a renewal or a revocation promptly, so nothing caches long.
  'cache-control': 'no-store',
};

function json(body, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: JSON_HEADERS });
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);

    if (request.method !== 'GET') {
      return json({ error: 'method_not_allowed' }, 405);
    }

    if (url.pathname === '/health') {
      return json({ ok: true });
    }

    const match = url.pathname.match(/^\/l\/([A-Za-z0-9._-]{1,128})$/);
    if (!match) {
      return json({ error: 'not_found' }, 404);
    }

    const stored = await env.LICENSES.get(match[1]);
    if (stored === null) {
      // No record at all. The app treats this the same as a revoked token once
      // the current one expires — it is how a licence that is never renewed dies.
      return json({ error: 'unknown_license' }, 404);
    }

    return new Response(stored, { status: 200, headers: JSON_HEADERS });
  },
};
