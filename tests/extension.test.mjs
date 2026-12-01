import {test} from "node:test";
import assert from "node:assert/strict";
import {csv,validateRecipe} from "../extension/core.js";
test("recipes cannot contain arbitrary code or private fields",()=>{
 for(const kind of ["links","tables","prices","outline"])assert.equal(validateRecipe({version:1,kind}),true);
 for(const r of [{version:1,kind:"field"},{version:1,kind:"links",url:"https://private.example"},{version:1,kind:"links",code:"alert(1)"},null])assert.equal(validateRecipe(r),false);
});
test("CSV escaping and spreadsheet formula guard",()=>{
 const s=csv([{title:'=SUM(1,2)',note:'a "quote"'}]);
 assert.ok(s.includes("'=SUM(1,2)"));assert.ok(s.includes('a ""quote""'));assert.equal(csv([]),"");
});
