// Visit statistics of the published site: Cloudflare Web Analytics, without cookies and without personal data.
//
// The token is public by design: the beacon puts it in every page, and Cloudflare counts a visit only for the
// hostname that the token is registered for. An empty string switches the statistics off. Builds in `astro dev`
// never add the beacon.
export const CLOUDFLARE_ANALYTICS_TOKEN = '47f9d4bfa1584f2b8e712f3abd6552d5';

/**
 * The attributes of the <script> element of Cloudflare's beacon, or null when there is no token.
 * The landing page and the editor (layouts/Base.astro) and the documentation (the head option of Starlight in
 * astro.config.mjs) use the same attributes.
 */
export function analyticsBeacon(token: string = CLOUDFLARE_ANALYTICS_TOKEN): Record<string, string | boolean> | null {
  if (!token) return null;
  return {
    type: 'module',   // as in Cloudflare's snippet; a module script runs after parsing, like defer
    src: 'https://static.cloudflareinsights.com/beacon.min.js',
    'data-cf-beacon': JSON.stringify({ token }),
  };
}
