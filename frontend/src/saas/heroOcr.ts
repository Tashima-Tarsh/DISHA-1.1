import { createWorker, OEM, PSM } from "tesseract.js";
import workerPath from "tesseract.js/dist/worker.min.js?url";
import corePath from "tesseract.js-core/tesseract-core-lstm.wasm.js?url";

import type { Json } from "./types";

export async function recognize(file: File) {
  const worker = await createWorker("eng", OEM.LSTM_ONLY,
    {workerPath, corePath, langPath:"/assets/ocr-eng-v1", workerBlobURL:false, cacheMethod:"none"});
  try {
    await worker.setParameters({tessedit_pageseg_mode:PSM.SINGLE_BLOCK});
    return (await worker.recognize(file)).data.text;
  } finally { await worker.terminate(); }
}

const clean = (s: string) => s.toLowerCase().replace(/[^a-z]+/g," ").trim();
const layout = ["ownership","captain_ownership","vice_ownership"];
export function suggestions(raw: string, rows: Json[], mode: string) {
  const byName = new Map<string,Set<number>>();
  rows.forEach((row,i) => {
    const full = clean(row.name);
    const words = full.split(" ");
    if (words.length < 2) return;
    for (const key of [full, words[0]+" "+words.at(-1), full[0]+" "+words.at(-1)]) {
      if (!byName.has(key)) byName.set(key,new Set());
      byName.get(key)!.add(i);
    }
  });
  const found = new Map<number,Json>();
  const duplicates = new Set<number>();
  for (const line of raw.split(/\r?\n/)) {
    const name = " "+clean(line)+" ";
    const matches = new Set<number>();
    for (const [alias,indices] of byName) {
      if (name.includes(" "+alias+" ")) indices.forEach(i => matches.add(i));
    }
    if (matches.size !== 1) continue;
    const i = [...matches][0];
    const values: Json = {};
    const pc = [...line.matchAll(/(?:^|[^\d.,-])(\d{1,3}(?:\.\d{1,3})?)\s*%/g)].map(m => Number(m[1]));
    if (pc.some(v => v > 100)) continue;
    if (mode === "auto") {
      for (const [key,label] of [["ownership","sel(?:ected)?"],["captain_ownership","c(?:aptain)?"],["vice_ownership","vc|vice"]]) {
        const match = line.match(new RegExp("\\b("+label+")\\s*[:=]?\\s*(\\d{1,3}(?:\\.\\d+)?)\\s*%","i"));
        if (match && Number(match[2])<=100) values[key] = Number(match[2]);
      }
    } else if (mode === "triple" && pc.length === 3) {
      layout.forEach((key,k) => { values[key] = pc[k]; });
    } else if (mode === "pair" && pc.length === 2) {
      values.captain_ownership = pc[0]; values.vice_ownership = pc[1];
    } else if (layout.includes(mode) && pc.length === 1) values[mode] = pc[0];
    const credit = line.match(/\b(?:cr|credits?)\s*[:=]?\s*(\d{1,2}(?:\.\d+)?)(?![\d.]|\s*%)/i)
      ?? (mode === "ownership" ? line.match(/\s(\d{1,2}(?:\.\d+)?)\s*$/) : null);
    if (credit && Number(credit[1])>0 && Number(credit[1])<=50) values.credits = Number(credit[1]);
    if (!Object.keys(values).length) continue;
    if (found.has(i)) duplicates.add(i);
    found.set(i,values);
  }
  duplicates.forEach(i => found.delete(i));
  return [...found.entries()];
}
