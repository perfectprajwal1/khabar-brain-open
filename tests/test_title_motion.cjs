// Run locally with node tests/test_title_motion.cjs. No network or render.
const ts=require('typescript'),fs=require('fs'),vm=require('vm'),assert=require('assert');
const source=fs.readFileSync('dev/thunder-top/title-word-motion.ts','utf8');
const ctx={exports:{}};
vm.runInNewContext(ts.transpile(source,{module:ts.ModuleKind.CommonJS}),ctx);
const m=ctx.exports.titleWordMotion;
assert.equal(m(0,30,0).opacity,1);
assert(m(0,30,0).scale<1);
assert(m(4,30,0).scale>1);
assert.equal(m(12,30,0).scale,1);
assert.equal(m(0,30,.5).opacity,0);
assert.equal(m(15,30,.5).opacity,1);
assert.equal(m(0,24,0).opacity,1);
assert.equal(m(24,24,0).scale,1);
console.log('8 title motion assertions pass');
