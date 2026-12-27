import * as A from "@node-projects/acad-ts"; import fs from "fs";
const [,,src,dst,ver="AC1032"]=process.argv; const buf=new Uint8Array(fs.readFileSync(src)); const notes={};
const on=(s,e)=>{const m=e||s; const k=`${m.notificationType??""} ${m.message??m}`.slice(0,160); notes[k]=(notes[k]||0)+1;};
const doc=A.DxfReader.readFromStream(buf,on);
doc.header.version=A.ACadVersion[ver];
const out=A.DwgWriter.writeToBuffer(doc,undefined,on); fs.writeFileSync(dst,Buffer.from(out));
console.log(dst, out.byteLength, "entities", [...doc.modelSpace.entities].length); Object.entries(notes).slice(0,12).forEach(([k,v])=>console.log("  note",v,k));
