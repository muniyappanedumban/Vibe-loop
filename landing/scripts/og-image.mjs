// Renders public/og-image.png (1200×630 social share card) from HTML using the site's own brand assets.
import { chromium } from 'playwright';
import { readFileSync } from 'node:fs';
const mark = readFileSync('public/loopvib-mark.svg', 'utf8');
const html = `<!doctype html><html><head><style>
*{margin:0;box-sizing:border-box} body{width:1200px;height:630px;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;background:#0c1638;color:#eef3ff;position:relative;overflow:hidden}
.g1{position:absolute;width:900px;height:900px;left:420px;top:-300px;background:radial-gradient(closest-side,rgba(47,107,255,.7),transparent 70%)}
.g2{position:absolute;width:700px;height:700px;left:700px;top:180px;background:radial-gradient(closest-side,rgba(124,92,255,.45),transparent 70%)}
.dots{position:absolute;inset:0;background-image:radial-gradient(rgba(255,255,255,.08) 1.5px,transparent 1.5px);background-size:28px 28px}
.wrap{position:absolute;left:80px;top:80px;right:80px}
.brand{display:flex;align-items:center;gap:20px;font-size:44px;font-weight:800;letter-spacing:-1px}.brand svg{width:84px;height:84px}
.brand b{color:#8db8ff}.by{font-size:22px;color:#b7b3d1;font-weight:600;margin-top:4px}
h1{font-size:84px;line-height:1.02;letter-spacing:-3px;margin-top:56px;font-weight:850}h1 span{color:#8db8ff}
p{font-size:28px;color:#cdc9e6;margin-top:28px}
.rings{position:absolute;right:70px;bottom:60px;width:300px;height:220px}
</style></head><body><div class="g1"></div><div class="g2"></div><div class="dots"></div>
<div class="wrap"><div class="brand">${mark}<div>Loop<b>Vib</b><div class="by">Crafted in Dharmapuri, Tamil Nadu</div></div></div>
<h1>Post loud. Talk quiet.<br><span>Stay in the loop.</span></h1><p>Glow · Hush · Stories · Videos · RAJI</p></div>
<svg class="rings" viewBox="0 0 64 64" fill="none" stroke-linecap="round"><g transform="rotate(-24 30 36)"><rect x="10" y="24" width="40" height="24" rx="12" stroke="rgba(124,108,255,.85)" stroke-width="6.5"/></g><path d="M46 12q6 2 8 8M49 4q10 3 13 13" stroke="rgba(47,107,255,.8)" stroke-width="4.5"/></svg>
</body></html>`;
const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1200, height: 630 } });
await p.setContent(html); await p.screenshot({ path: 'public/og-image.png' }); await b.close();
console.log('wrote public/og-image.png');
