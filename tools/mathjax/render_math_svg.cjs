'use strict';

const readline = require('readline');
const { mathjax } = require('mathjax-full/js/mathjax.js');
const { TeX } = require('mathjax-full/js/input/tex.js');
const { SVG } = require('mathjax-full/js/output/svg.js');
const { liteAdaptor } = require('mathjax-full/js/adaptors/liteAdaptor.js');
const { RegisterHTMLHandler } = require('mathjax-full/js/handlers/html.js');
const { AllPackages } = require('mathjax-full/js/input/tex/AllPackages.js');

const adaptor = liteAdaptor();
RegisterHTMLHandler(adaptor);

const packages = AllPackages.filter((pkg) => pkg !== 'noerrors' && pkg !== 'noundefined');
const texInput = new TeX({ packages });
const svgOutput = new SVG({ fontCache: 'none' });
const doc = mathjax.document('', { InputJax: texInput, OutputJax: svgOutput });

function escapeXml(text) {
  return String(text)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');
}

function cleanSvgForEpub(rawSvg, rawTex, display) {
  let out = rawSvg
    .replace(/\s+(?:data-[A-Za-z0-9_.:-]+|aria-[A-Za-z0-9_.:-]+|role|focusable|id)\s*=\s*(?:"[^"]*"|'[^']*')/g, '');

  const cls = display ? 'math-svg math-svg-block' : 'math-svg math-svg-inline';
  const mOpen = out.match(/^<svg\b([^>]*)>/);
  if (!mOpen) {
    return out;
  }

  let attrs = mOpen[1];
  if (!/\bxmlns\s*=/.test(attrs)) {
    attrs = ` xmlns="http://www.w3.org/2000/svg"${attrs}`;
  }
  if (/\bclass\s*=/.test(attrs)) {
    attrs = attrs.replace(/\bclass\s*=\s*(?:"[^"]*"|'[^']*')/, `class="${cls}"`);
  } else {
    attrs = `${attrs} class="${cls}"`;
  }

  const titleEl = `<title>${escapeXml(rawTex)}</title>`;
  return `<svg${attrs}>${titleEl}${out.slice(mOpen[0].length)}`;
}

const rl = readline.createInterface({
  input: process.stdin,
  crlfDelay: Infinity,
});

rl.on('line', (line) => {
  const trimmed = line.trim();
  if (!trimmed) {
    return;
  }
  try {
    const req = JSON.parse(trimmed);
    const tex = String(req.tex || '');
    const display = Boolean(req.display);
    const node = doc.convert(tex, { display });
    const inner = adaptor.innerHTML(node);
    const svgMatch = inner.match(/<svg\b[\s\S]*<\/svg>/);
    if (!svgMatch) {
      process.stdout.write(JSON.stringify({ ok: false, error: 'no svg output' }) + '\n');
      return;
    }
    const cleanSvg = cleanSvgForEpub(svgMatch[0], tex, display);
    process.stdout.write(JSON.stringify({ ok: true, svg: cleanSvg }) + '\n');
  } catch (err) {
    process.stdout.write(
      JSON.stringify({ ok: false, error: err && err.message ? err.message : String(err) }) + '\n'
    );
  }
});
