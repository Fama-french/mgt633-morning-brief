// Renders report/0*.md + appendix.md into report/MorningBrief_Report.pdf
// Usage: node tools/report-build/render.js
const fs = require('fs');
const path = require('path');
const { marked } = require('marked');
const { chromium } = require('playwright');

const ROOT = path.resolve(__dirname, '..', '..');
const REPORT_DIR = path.join(ROOT, 'report');
const REPO_URL = 'https://github.com/Fama-french/mgt633-morning-brief';

const SECTIONS = [
  '01-user-and-job.md',
  '02-it-works.md',
  '03-is-it-any-good.md',
  '04-what-it-costs.md',
  '05-autonomy-and-safety.md',
  '06-beyond-the-user.md',
  '07-limits-and-next-steps.md',
  '08-team-and-ai-use.md',
  'appendix.md',
];

function stripOwnerNote(html) {
  // Drop the leading "> Owner: ... Draft ..." blockquote editorial notes from the submitted PDF.
  return html.replace(/<blockquote>[\s\S]*?<\/blockquote>\s*/, '');
}

function countWords(md) {
  const body = md
    .replace(/^>.*$/gm, '') // blockquote editorial notes
    .replace(/!\[[^\]]*\]\([^)]*\)/g, '') // images
    .replace(/\[([^\]]+)\]\([^)]*\)/g, '$1') // links -> text
    .replace(/[#*_`|>-]/g, ' ');
  return body.split(/\s+/).filter(Boolean).length;
}

function main() {
  let bodyHtml = '';
  let totalWords = 0;
  for (const file of SECTIONS) {
    const full = path.join(REPORT_DIR, file);
    let md = fs.readFileSync(full, 'utf8');
    if (file === 'appendix.md') {
      const claudeMd = fs.readFileSync(path.join(ROOT, 'CLAUDE.md'), 'utf8').trim();
      const systemPrompt = fs.readFileSync(path.join(ROOT, 'pipeline/brief/prompts/system_v1.md'), 'utf8').trim();
      md = md.replace('{{CLAUDE_MD}}', claudeMd).replace('{{SYSTEM_PROMPT}}', systemPrompt);
    }
    if (file !== 'appendix.md') totalWords += countWords(md);
    let html = marked.parse(md);
    html = stripOwnerNote(html);
    // Evidence links: point at the repo on GitHub, never at a local file:// path (which would leak the
    // builder's folder and break for the reader). Images (src=) stay local so they are embedded.
    html = html.replace(/href="(?![a-z]+:|#)([^"]+)"/gi, (m, rel) => {
      const repoPath = path.posix.normalize(path.posix.join('report', rel)).replace(/^\.\//, '');
      return `href="${REPO_URL}/blob/main/${repoPath}"`;
    });
    const sectionClass = file === 'appendix.md' ? 'section appendix' : 'section';
    bodyHtml += `<section class="${sectionClass}">${html}</section>\n`;
  }

  const css = `
  @page { margin: 60px 56px 70px 56px; }
  * { box-sizing: border-box; }
  body {
    font-family: 'Avenir Next', Avenir, Helvetica, Arial, sans-serif;
    color: #142338;
    background: #FFFFFF;
    font-size: 11.5pt;
    line-height: 1.55;
  }
  .cover {
    /* Fixed physical height, not 100vh: in Chromium's print-to-PDF, vh units resolve against the
       live viewport, not the @page content box, which left a near-blank page 2 after this cover. */
    height: 9.2in;
    display: flex;
    flex-direction: column;
    justify-content: center;
    page-break-after: always;
    overflow: hidden;
  }
  .cover .wordmark {
    font-family: Georgia, 'Times New Roman', serif;
    font-size: 46pt;
    color: #142338;
    margin-bottom: 8px;
  }
  .cover .tagline { color: #64748B; font-size: 14pt; margin-bottom: 48px; }
  .cover .meta { color: #64748B; font-size: 11pt; }
  .cover .meta b { color: #142338; }
  .cover hr { border: none; border-top: 1px solid #E2E7EC; margin: 32px 0; }

  section.section { page-break-before: always; }
  section.section:first-of-type { page-break-before: auto; }

  h1 {
    font-family: Georgia, 'Times New Roman', serif;
    font-size: 20pt;
    color: #142338;
    border-bottom: 2px solid #142338;
    padding-bottom: 8px;
    margin-top: 0;
  }
  h2 { font-family: Georgia, serif; font-size: 14pt; color: #142338; margin-top: 28px; }
  h3 { font-size: 12pt; color: #142338; }
  p { margin: 10px 0; }
  a { color: #176B52; text-decoration: none; border-bottom: 1px solid #176B52; }
  strong { color: #142338; }
  table { border-collapse: collapse; width: 100%; margin: 14px 0; font-size: 10pt; }
  th, td { border: 1px solid #E2E7EC; padding: 6px 9px; text-align: left; vertical-align: top; }
  th { background: #F7F8FA; color: #142338; font-weight: 600; }
  tr:nth-child(even) td { background: #FAFBFC; }
  code, pre { font-family: 'Menlo', monospace; font-size: 9.5pt; background: #F7F8FA; }
  code { padding: 1px 5px; border-radius: 3px; border: 1px solid #E2E7EC; }
  img { max-width: 100%; border: 1px solid #E2E7EC; border-radius: 4px; margin: 10px 0; }
  blockquote {
    border-left: 3px solid #A66A12;
    margin: 10px 0; padding: 6px 14px;
    color: #64748B; background: #FFFBF2; font-size: 10pt;
  }
  ul, ol { margin: 8px 0; padding-left: 22px; }
  li { margin: 4px 0; }
  .appendix h1 { color: #64748B; border-bottom-color: #64748B; }
  `;

  const html = `<!DOCTYPE html><html><head><meta charset="utf-8"><style>${css}</style></head><body>
  <div class="cover">
    <div class="wordmark">Morning&nbsp;Brief</div>
    <div class="tagline">A personalized, source-checked market scan for buy-side analysts</div>
    <hr>
    <div class="meta">
      <p><b>MGT 633 &mdash; Put AI to Work</b> &middot; Final project report</p>
      <p>Team: Karl-Edouard Charles &middot; Anna Juskewitz &middot; Charles Adenot &middot; Leo &middot; Lourdes Biritos</p>
      <p>Submitted: December 18, 2026</p>
    </div>
  </div>
  ${bodyHtml}
  </body></html>`;

  const outHtml = path.join(REPORT_DIR, '_report_render.html');
  fs.writeFileSync(outHtml, html, 'utf8');
  console.log(`Word count (sections 1-8, excl. appendix): ${totalWords}`);

  (async () => {
    const browser = await chromium.launch();
    const page = await browser.newPage();
    await page.goto('file://' + outHtml, { waitUntil: 'load' });
    const outPdf = path.join(REPORT_DIR, 'MorningBrief_Report.pdf');
    await page.pdf({
      path: outPdf,
      format: 'Letter',
      printBackground: true,
      displayHeaderFooter: true,
      headerTemplate: '<div></div>',
      footerTemplate: `
        <div style="font-size:8px; width:100%; text-align:center; color:#64748B; font-family: Helvetica, Arial, sans-serif; padding-top:4px;">
          Morning Brief &middot; MGT 633 final project &middot; <span class="pageNumber"></span> / <span class="totalPages"></span>
        </div>`,
      margin: { top: '60px', bottom: '70px', left: '56px', right: '56px' },
    });
    await browser.close();
    console.log('Wrote', outPdf);
  })();
}

main();
