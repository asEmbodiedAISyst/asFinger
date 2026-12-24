// @ts-check
import { defineConfig } from 'astro/config';
import react from '@astrojs/react';
import starlight from '@astrojs/starlight';
import { analyticsBeacon } from './src/data/analytics.ts';

// Where the site is served. The defaults are the published site, at the root of its own domain
// (https://asfinger.projects.weijinqi.com/), which also suits `npm run dev`. .github/workflows/pages.yml takes both values from the
// repository's Pages settings. A copy published as a GitHub Pages project site without a custom domain
// (https://<owner>.github.io/<repo>/) gets SITE_URL=https://<owner>.github.io BASE_PATH=/<repo>/.
const env = /** @type {any} */ (globalThis).process?.env ?? {};
const site = env.SITE_URL || 'https://asfinger.projects.weijinqi.com';
const base = env.BASE_PATH || '/';

// Visit statistics (src/data/analytics.ts): the beacon goes only into production builds (`astro build` sets
// NODE_ENV=production, `astro dev` sets development) and only when the token is set.
const beacon = env.NODE_ENV === 'production' ? analyticsBeacon() : null;

// The landing page and the editor are plain Astro pages (src/pages). Starlight serves the documentation under
// /docs/ (English, the root locale) and /zh/docs/ (Chinese). Its content is generated from ../docs by
// scripts/sync-docs.mjs; the sections below are the three folders docs/<language>/{user,developer,agents}.
const section = (/** @type {string} */ label, /** @type {string} */ zh, /** @type {string} */ dir) =>
  ({ label, translations: { 'zh-CN': zh }, items: [{ autogenerate: { directory: `docs/${dir}` } }] });

export default defineConfig({
  site,
  base,
  output: 'static',
  integrations: [
    starlight({
      title: 'asFinger',
      description: 'asFinger: a parametric push rod with a phone as the wrist camera, for a robot arm or a human hand.',
      favicon: '/favicon.svg',
      head: beacon ? [{ tag: 'script', attrs: beacon }] : [],
      defaultLocale: 'root',
      locales: {
        root: { label: 'English', lang: 'en' },
        zh: { label: '中文', lang: 'zh-CN' },
      },
      social: [{ icon: 'github', label: 'GitHub', href: 'https://github.com/asEmbodiedAISyst/asFinger' }],
      sidebar: [
        { label: 'Overview', translations: { 'zh-CN': '概览' }, slug: 'docs' },
        section('User guide', '使用指南', 'user'),
        section('Developer guide', '开发指南', 'developer'),
        section('Agent guides', 'Agent 指南', 'agents'),
        { label: 'Glossary', translations: { 'zh-CN': '术语表' }, slug: 'docs/glossary' },
      ],
      customCss: ['./src/styles/docs.css'],
      routeMiddleware: './src/routeData.ts',   // the social card image (src/social.ts)
    }),
    react(),
  ],
  vite: {
    worker: { format: 'es' },
    optimizeDeps: { exclude: ['manifold-3d'] },
  },
});
