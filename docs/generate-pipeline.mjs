import { readFileSync, writeFileSync } from 'node:fs';

const html = readFileSync(new URL('workshop-pipeline.html', import.meta.url), 'utf8');
const diagrams = html.match(/<svg\b[^>]*>[\s\S]*?<\/svg>/g);
if (diagrams?.length !== 1) throw new Error('Expected one inline pipeline SVG');

const banner = '<!-- Generated from workshop-pipeline.html by generate-pipeline.mjs. -->';
writeFileSync(new URL('workshop-pipeline.svg', import.meta.url), `${banner}\n${diagrams[0]}\n`);
