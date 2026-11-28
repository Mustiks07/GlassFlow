// Reproducible raster exports of the supplied vector master, without tracing or redesign.
import {chromium} from '@playwright/test';
import {readFile,mkdir} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
const root=fileURLToPath(new URL('../../../',import.meta.url));
const svg=await readFile(root+'apps/web/public/brand/glassflow-g-master.svg','utf8');
await mkdir(root+'packaging/icons',{recursive:true});
const browser=await chromium.launch();
try {
 const page=await browser.newPage({viewport:{width:1024,height:1024}});
 await page.setContent(`<html><head><style>body{margin:0;background:transparent}svg{display:block;width:1024px;height:1024px}</style></head><body>${svg}</body></html>`);
 await page.screenshot({path:root+'packaging/icons/glassflow-g-1024.png',omitBackground:true});
}finally{await browser.close();}
