import fs from "node:fs";
import path from "node:path";
import ts from "typescript";
import assert from "node:assert/strict";
import {createRequire} from "node:module";
const req=createRequire(import.meta.url);
const modules=new Map();
function load(filename){
 if(modules.has(filename))return modules.get(filename).exports;
 const module={exports:{}};modules.set(filename,module);
 const code=ts.transpileModule(fs.readFileSync(filename,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,jsx:ts.JsxEmit.ReactJSX,target:ts.ScriptTarget.ES2022}}).outputText;
 new Function("require","module","exports",code)(name=>name.startsWith("./")?load(path.resolve(path.dirname(filename),name+(name.endsWith("PlayerIntake")?".tsx":".ts"))):req(name),module,module.exports);
 return module.exports;
}
const root=path.resolve("src/components");
load(path.join(root,"extractMatchReport.test.ts")).verifyExtractedReport();
const {importPool,encodePool,decodePool}=load(path.join(root,"PlayerIntake.tsx"));
const rows=importPool("name,side,role,credits,selected_pct,captain_pct\nTest Name,A,WK,9,80,12\nOther Name,B,BAT,,10,","A","B");
assert.equal(rows[1].credits,"");assert.equal(rows[1].captain,"");
assert.equal(decodePool(encodePool([{...rows[0],name:"Test Name "}]))[0].name,"Test Name ");
console.log("STRUCTURED_INTAKE_TESTS_PASS");
