// Optional evidence capture. Run with Playwright available in NODE_PATH.
const { chromium } = require('playwright');
const fs = require('node:fs/promises');
const path = require('node:path');

async function main() {
  const [base, ...args] = process.argv.slice(2);
  const browser = await chromium.launch({
    executablePath: process.env.CHROME_PATH || '/usr/bin/google-chrome',
    headless: true,
  });
  try {
    const page = await browser.newPage({ viewport: { width: 1320, height: 640 } });
    for (let i = 0; i < args.length; i += 3) {
      const [suffix, image, marker] = args.slice(i, i + 3);
      await page.goto(new URL(suffix, base).toString(), { waitUntil: 'networkidle' });
      await page.getByText('Code212-Projets', { exact: true }).first().waitFor({ timeout: 10000 });
      if (marker) {
        const found = await page.evaluate((needle) => {
          const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
          while (walker.nextNode()) {
            const node = walker.currentNode;
            if (!node.textContent.includes(needle)) continue;
            const selection = document.createRange();
            const index = node.textContent.indexOf(needle);
            selection.setStart(node, index);
            selection.setEnd(node, index + needle.length);
            const box = selection.getBoundingClientRect();
            window.scrollBy(0, box.top - 240);
            return true;
          }
          return false;
        }, marker);
        if (!found) throw new Error(`Texte non trouvé à ${suffix} : ${marker}`);
      }
      await fs.mkdir(path.dirname(image), { recursive: true });
      await page.screenshot({ path: image });
    }
  } finally {
    await browser.close();
  }
}
main().catch(error => { console.error(error); process.exitCode = 1; });
