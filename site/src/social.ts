// The social card: the picture a chat app or a social network shows with a link to the site.
// Layouts/Base.astro (landing page, editor) and routeData.ts (documentation) put it into the page head.
// The images are made by scripts/social-card.mjs and live in public/social/.
import type { Lang } from './i18n';

export const SOCIAL_CARD = { width: 1200, height: 630 };

const ALT: Record<Lang, string> = {
  en: 'asFinger editor: a push rod with a phone as the wrist camera, mounted on a robot arm, configured in the browser',
  zh: 'asFinger 编辑器：装在机械臂上的推杆 + 手机腕部相机，在浏览器里配置',
};

export function socialCard(lang: Lang) {
  return { image: `social/card-${lang}.png`, alt: ALT[lang], locale: lang === 'zh' ? 'zh_CN' : 'en_US' };
}
