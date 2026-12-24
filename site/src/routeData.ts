// Starlight route middleware (astro.config.mjs, routeMiddleware): adds the social card image to the head of the
// documentation pages. Starlight writes the other Open Graph and twitter: tags itself.
import { defineRouteMiddleware } from '@astrojs/starlight/route-data';
import { SOCIAL_CARD, socialCard } from './social';

export const onRequest = defineRouteMiddleware((context) => {
  const route = context.locals.starlightRoute;
  const card = socialCard(route.lang?.startsWith('zh') ? 'zh' : 'en');
  const base = import.meta.env.BASE_URL.replace(/\/$/, '');
  const image = new URL(`${base}/${card.image}`, context.site ?? 'https://asfinger.projects.weijinqi.com').href;
  const meta = (attrs: Record<string, string>) => route.head.push({ tag: 'meta', attrs, content: '' });
  meta({ property: 'og:image', content: image });
  meta({ property: 'og:image:type', content: 'image/png' });
  meta({ property: 'og:image:width', content: String(SOCIAL_CARD.width) });
  meta({ property: 'og:image:height', content: String(SOCIAL_CARD.height) });
  meta({ property: 'og:image:alt', content: card.alt });
  meta({ name: 'twitter:image', content: image });
  meta({ name: 'twitter:image:alt', content: card.alt });
});
