// Makes the social cards public/social/card-<lang>.png (1200 × 630): the picture a chat app or a social network
// shows with a link to the site (src/social.ts puts them into the page head).
// Each card is the logo, the name and one line of text beside a screenshot of the editor in that language.
//
//   npm run build && npm run preview          # in another terminal
//   node scripts/social-card.mjs [http://localhost:4321/]
//
// Needs Playwright with a Chromium (npm i -g playwright && npx playwright install chromium); it is not a
// dependency of the site, and the build does not run this script. Run it again when the editor's look changes.
import { createRequire } from 'node:module';
import { mkdirSync, readFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const site = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const base = (process.argv[2] || 'http://localhost:4321/').replace(/\/?$/, '/');
const out = join(site, 'public', 'social');
const W = 1200, H = 630;

let chromium;
try { ({ chromium } = createRequire(import.meta.url)('playwright')); } catch {
  console.error('Playwright is not installed: npm i -g playwright && npx playwright install chromium'); process.exit(1);
}

const logo = readFileSync(join(site, 'src/components/logo.svg'), 'utf8').replace(/<metadata>[\s\S]*?<\/metadata>/, '');
const TEXT = {
  en: { path: 'editor/', lead: 'A parametric push rod with a phone as the wrist camera, for a robot arm or a human hand.',
    sub: 'Configure it in the browser, export STL and the config.', tag: 'asFinger editor' },
  zh: { path: 'zh/editor/', lead: '参数化推杆 + 手机腕部相机，装在机械臂或人手上。',
    sub: '在浏览器里配置，导出 STL 和配置文件。', tag: 'asFinger 编辑器' },
};

// The editor as a first visit sees it, with the Pusher cards open: the camera then moves to the tool.
async function shot(browser, lang) {
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1, colorScheme: 'light' });
  await page.goto(base + TEXT[lang].path);
  await page.waitForSelector('.status.ok', { timeout: 180000 });
  await page.click('.rail-btn >> nth=2');
  await page.waitForTimeout(2500);   // the camera flies to the pusher
  const png = await page.screenshot();
  await page.close();
  return png.toString('base64');
}

function card(lang, img) {
  const t = TEXT[lang];
  return `<!doctype html><html><head><meta charset="utf-8"><style>
  * { box-sizing: border-box; margin: 0; }
  body { width: ${W}px; height: ${H}px; overflow: hidden; background: #f5f5f2; color: #15171c;
    font-family: Inter, -apple-system, "PingFang SC", "Noto Sans SC", "Noto Sans CJK SC", "Microsoft YaHei", sans-serif; }
  .text { position: absolute; left: 64px; top: 64px; width: 440px; height: ${H - 128}px; display: flex; flex-direction: column; }
  .brand { display: flex; align-items: center; gap: 18px; }
  .brand svg { width: 84px; height: 84px; color: #15171c; }
  .brand b { font-size: 68px; font-weight: 800; letter-spacing: -1.5px; }
  .tag { display: inline-block; margin-top: 26px; padding: 6px 14px; border-radius: 999px; background: #2f5bd3; color: #fff; font-size: 20px; font-weight: 700; align-self: flex-start; }
  .lead { margin-top: 22px; font-size: ${lang === 'zh' ? 32 : 30}px; line-height: 1.32; font-weight: 700; }
  .sub { margin-top: 16px; font-size: 22px; line-height: 1.4; color: #4a505c; }
  .url { margin-top: auto; font-size: 19px; color: #8a909c; font-weight: 600; }
  .win { position: absolute; left: 540px; top: 64px; width: 880px; height: 550px; border-radius: 16px; overflow: hidden;
    border: 1px solid #deded8; box-shadow: 0 2px 6px rgba(20,22,28,.08), 0 24px 60px rgba(20,22,28,.16); background: #f0f0ec; }
  .win img { display: block; width: 880px; height: 550px; object-fit: cover; object-position: 0 0; }
  </style></head><body>
  <div class="text">
    <div class="brand">${logo}<b>asFinger</b></div>
    <span class="tag">${t.tag}</span>
    <p class="lead">${t.lead}</p>
    <p class="sub">${t.sub}</p>
    <p class="url">asembodiedaisyst.github.io/asFinger</p>
  </div>
  <div class="win"><img src="data:image/png;base64,${img}"></div>
  </body></html>`;
}

const browser = await chromium.launch();
mkdirSync(out, { recursive: true });
for (const lang of Object.keys(TEXT)) {
  const img = await shot(browser, lang);
  const page = await browser.newPage({ viewport: { width: W, height: H }, deviceScaleFactor: 1 });
  await page.setContent(card(lang, img));
  await page.waitForTimeout(300);
  await page.screenshot({ path: join(out, `card-${lang}.png`) });
  await page.close();
  console.log(`public/social/card-${lang}.png`);
}
await browser.close();
