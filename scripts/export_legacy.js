// Executes only the legacy data/generator declarations, never the page UI.
const fs = require('fs');
const path = require('path');
const input = process.argv[2] || path.join(__dirname, '..', 'legacy', 'Matematika tayorlov.html');
const output = process.argv[3] || path.join(__dirname, '..', 'legacy', 'export.json');
const html = fs.readFileSync(input, 'utf8');
const match = html.match(/<script[^>]*>([\s\S]*?)<\/script>/i);
if (!match) throw new Error('Legacy HTML ichida JavaScript topilmadi.');
const marker = '/* ===== ILOVA: holat';
const end = match[1].indexOf(marker);
if (end < 0) throw new Error('Legacy UI/data chegarasi topilmadi; eksport bekor qilindi.');
const exportCode = `
const sample = (g, seed) => {
  const R = mkR(hashStr(seed));
  for (let n=0; n<60; n++) { const q=inst(g,R); if(q) return q; }
  return null;
};
const catalog = GENS.filter(g=>!g.orphan).map((g,i)=>({
  id:g.id, kind:g.k, topic:g.t, level:g.lv, samples:Array.from({length:8},(_,j)=>sample(g,'promath-'+g.id+'-'+j)).filter(Boolean)
}));
const variantsOut = {ms:variants('ms'),at:variants('at')};
const coreAt = variantsOut.at.map(v=>v.filter(q=>q.topic!==PED));
fs.writeFileSync(output, JSON.stringify({
  version:1, topics:TOPICS, blocks:BLOCKS, sections:SEC, theory:TH,
  normTopic:NORM, pedagogyTopic:PED, certificate: {variantCount:NVAR, ms:variantsOut.ms, at:coreAt, atPedagogy:variantsOut.at.map(v=>v.filter(q=>q.topic===PED))},
  generators:catalog
}), 'utf8');
`;
// Run source and exporter together so the legacy const declarations stay in scope.
new Function('fs', 'output', match[1].slice(0, end) + exportCode)(fs, output);
console.log(`Exported legacy content to ${output}`);
