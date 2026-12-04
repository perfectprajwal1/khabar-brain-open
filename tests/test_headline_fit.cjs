// Run locally with node tests/test_headline_fit.cjs. No network or render.
// Guards the fact-card headline fit: no title length may push the stock
// visual up over the text (the 2026-12-03 Lumbini clip).
const ts=require('typescript'),fs=require('fs'),vm=require('vm'),assert=require('assert');
const source=fs.readFileSync('dev/thunder-top/headline-fit.ts','utf8');
const ctx={exports:{}};
vm.runInNewContext(ts.transpile(source,{module:ts.ModuleKind.CommonJS}),ctx);
const {headlineFontSize,estimatedHeadlineHeight,HEADLINE_MAX_H}=ctx.exports;

// Legacy size bands are preserved when the title fits.
assert.equal(headlineFontSize('x'.repeat(66)),77);
assert.equal(headlineFontSize('x'.repeat(67)),64);
assert.equal(headlineFontSize('x'.repeat(84)),64);
assert.equal(headlineFontSize('one two three four five six seven eight nine ten'),77);

// The real clipped claim (2026-12-03 Lumbini run, FACT 1 OF 3, 202 chars).
const lumbini="The Lord Buddha was born in 623 BC in the sacred area of Lumbini located in the Terai plains of southern Nepal, testified by the inscription on the pillar erected by the Mauryan Emperor Asoka in 249 BC.";
assert.equal(lumbini.length,202);
const s=headlineFontSize(lumbini);
assert(s<56,'202-char title must shrink below 56, got '+s);
assert(estimatedHeadlineHeight(lumbini,s)<=HEADLINE_MAX_H);

// Every title length up to 1000 chars fits above the visual floor.
let prev=Infinity;
for(let n=1;n<=1000;n+=7){
  const t='word '.repeat(Math.ceil(n/5)).trim();
  const size=headlineFontSize(t);
  assert(size<=prev,'size must not grow with length at '+n);
  assert(estimatedHeadlineHeight(t,size)<=HEADLINE_MAX_H,'title of '+t.length+' chars overflows at size '+size);
  prev=size;
}
assert.equal(headlineFontSize('word '.repeat(300).trim()),18);
console.log('headline fit assertions pass');
