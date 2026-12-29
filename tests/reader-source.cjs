// Offline regression tests for the exact parser used by archive and recent orders.
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync(process.argv[2]||'scripts/parse-sheets.js','utf8');
class Node {
 constructor(tag){this.tag=tag;this.children=[];this.value='';this.className='';this.classList={add:c=>{this.className+=' '+c}}}
 get childNodes(){return this.children}
 append(...nodes){for(const node of nodes){if(node.tag==='fragment')this.append(...node.children);else this.children.push(node)}}
 replaceChildren(...nodes){this.children=[];this.value='';this.append(...nodes)}
 set textContent(v){this.value=String(v);this.children=[]}
 get textContent(){return this.value+this.children.map(n=>n.textContent).join('')}
 querySelector(selector){return this.children.find(n=>selector==='.court-sheet'?n.className==='court-sheet':n.tag==='p'||n.className.includes('court-page-marker')||n.tag==='h3'&&!n.className.includes('court-document-heading'))||null}
}
const document={createDocumentFragment:()=>new Node('fragment'),createElement:t=>new Node(t)};
const parser=new vm.Script('(function(){'+source+'})()');
const compact=s=>s.replace(/\s/g,'');
function verify(original,pages,field=()=>'',courtName='Test Court'){
 const body=new Node('article');parser.runInNewContext({body,document,original,field,courtName},{timeout:5000});
 assert.equal(body.children.length,pages,'source page count');
 assert(body.children.every(sheet=>sheet.className==='court-sheet'));
 assert.equal(compact(body.textContent),compact(original),'retain every source character except layout whitespace');
 return body;
}
verify('ORDER\nFirst page\n-----\n[REDACTED]\fSecond page\nPage 2 of 2\nFinal direction',2);
verify('1\nORDER\nText\n\n2\nNext page',2,k=>k==='pages'?'2':'');
verify('Page 1 of 2\nFirst passage\nPage 2 of 2\nSecond passage',2,k=>k==='pages'?'2':'');
verify('ORDER\n<not-markup> & text\n***\n[REDACTED]',1);
verify('First page\f\fSecond page\f',2);
verify('1/2 REFERENCE.doc\nORDER\nFirst paragraph\n2/2 REFERENCE.doc\nSecond paragraph',2,k=>k==='pages'?'2':'');
verify('# Heading\nA legal paragraph.',1);
const caption=verify('IN THE HIGH COURT\nCounsel, Advocate\n{{\n\n-Versus-\nRespondent\nORDER\nClause {a} remains.\n{{\nBody text.',1);
assert.equal(caption.children[0].children.filter(n=>n.className==='court-caption-decoration').length,1);
assert.equal(caption.children[0].children.find(n=>n.className==='court-caption-decoration').textContent,'{{');
const physical=new Node('article');
parser.runInNewContext({body:physical,document,original:'\fFirst text\f\fLast text\f\f',field:k=>k==='pages'?'5':k==='pagination'?'verified':'',courtName:'Test Court'},{timeout:5000});
assert.equal(physical.children.length,5);
assert.deepEqual(physical.children.map(s=>s.className.includes('court-unavailable-sheet')),[true,false,true,false,true]);
assert.equal(physical.children.filter(s=>!s.className.includes('court-unavailable-sheet')).map(s=>s.textContent).join(''),'First textLast text');
console.log('Shared reader source regressions passed');
