const assert=require('node:assert/strict');
const parse=require('../scripts/court-links.js');
const catalog={acts:{ipc:['Indian Penal Code, 1860'],crpc:['Code of Criminal Procedure, 1973'],ni:['Negotiable Instruments Act, 1881'],tax:['Income-tax Act, 2025']},articles:{226:'/laws/constitution/art-226/'}};
for(const [text,want] of [
 ['Section 138 of the Negotiable Instruments Act, 1881',['ni:138']],
 ['U/S 438 Cr.P.C.',['crpc:438']],
 ['Sections 302/34, 120-B I.P.C.',['ipc:302','ipc:34','ipc:120B']],
 ['Article 226 of the Constitution of India',['constitution:226']],
 ['Section 173(2) of the Code of Criminal Procedure, 1973',['crpc:173']],
 ['Section 138 of the Act',[]],
 ['Article 226 of the agreement',[]],
 ['Section 13 of the Income-tax Act, 1961',[]],
 ['Sections 3 and 4 of an unknown statute',[]]
])assert.deepEqual([...parse(text,catalog).keys()],want,text);
