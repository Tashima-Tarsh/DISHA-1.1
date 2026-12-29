import { useEffect, useState } from "react";
import { suggestions } from "./heroRows";
import type { Json } from "./types";

const fields = [
  ["credits", "Credits"], ["ownership", "Selected %"],
  ["captain_ownership", "C %"], ["vice_ownership", "VC %"],
] as const;

export function ScreenshotReview({ text, apply }: { text: string; apply: (value: string) => void }) {
  const [file, setFile] = useState<File>();
  const [preview, setPreview] = useState("");
  const [hash, setHash] = useState("");
  const [error, setError] = useState("");
  const [ocr,setOcr] = useState("");
  const [layout,setLayout] = useState("auto");
  const [busy,setBusy] = useState(false);
  useEffect(() => {
    if (!file) return;
    let active = true;
    const reader = new FileReader();
    reader.onload = () => { if (active) setPreview(String(reader.result)); };
    reader.readAsDataURL(file);
    setBusy(true);
    void import("./heroOcr").then(m=>m.recognize(file)).then(raw => {
      if (active && raw.trim()) setOcr(raw);
      else if (active) setError("No readable text. Crop the image to the player rows and try again.");
    }).catch(() => { if (active) setError("Automatic reading failed. Use manual review below."); })
      .finally(() => { if (active) setBusy(false); });
    void file.arrayBuffer().then(bytes => crypto.subtle.digest("SHA-256", bytes)).then(digest => {
      if (active) setHash(Array.from(new Uint8Array(digest), b => b.toString(16).padStart(2, "0")).join(""));
    }).catch(() => { if (active) setError("Could not fingerprint image. Use HTTPS and retry."); });
    return () => { active = false; reader.abort(); };
  }, [file]);

  let rows: Json[] = [];
  try {
    const parsed = JSON.parse(text);
    if (Array.isArray(parsed) && parsed.every(p => p?.id && p?.name)) rows = parsed;
  } catch { /* Keep the JSON editor available for corrections. */ }

  const draft = suggestions(ocr,rows,layout);
  return <details>
    <summary>Review a Hero11 screenshot</summary>
    <p className="fine">The image stays in this browser. OCR runs automatically. Compare each suggested value with the image before applying. Blank fields keep existing values. Check the contest size separately.</p>
    <input aria-label="Hero11 screenshot" type="file" accept="image/png,image/jpeg,image/webp" onChange={e => {
      const next = e.target.files?.[0];
      setOcr(""); setBusy(false); setHash(""); setPreview(""); setFile(undefined); setError("");
      if (!next) return;
      if (!["image/png","image/jpeg","image/webp"].includes(next.type) || next.size > 8000000)
        return setError("Choose a PNG, JPEG or WebP up to 8 MB.");
      setFile(next);
    }} />
    {error && <p role="alert">{error}</p>}
    {preview && <div style={{maxHeight:"42vh",overflow:"auto"}}>
      <img src={preview} alt="Hero11 values for manual review" style={{width:"100%"}} onError={() => { setFile(undefined); setPreview(""); setError("Unreadable screenshot."); }} />
    </div>}
    {busy && <p role="status">Reading player names and percentages locally…</p>}
    {hash && ocr && <div className="stack">
      <label>Screenshot columns<select value={layout} onChange={e=>setLayout(e.target.value)}>
        <option value="auto">Read labelled values</option>
        <option value="ownership">Selected % · credits last</option>
        <option value="pair">C % · VC %</option>
        <option value="triple">Selected % · C % · VC %</option>
        <option value="captain_ownership">Captain %</option>
        <option value="vice_ownership">Vice-captain %</option>
      </select></label>
      <label>Detected text · correct before applying<textarea rows={5} value={ocr} onChange={e=>setOcr(e.target.value)} /></label>
      {!draft.length && <p>No unambiguous rows. Check column order, names and % signs.</p>}
      {draft.map(([i,patch]) => <div key={i}>{rows[i].name} · {Object.entries(patch).map(([k,v])=>k+" "+v).join(" · ")}</div>)}
      <button className="btn" type="button" disabled={!draft.length} onClick={()=>{
        const next = [...rows];
        for (const [i,patch] of draft) next[i] = {...rows[i],...patch,
          source:[rows[i].source,"Hero11 reviewed OCR "+Object.keys(patch).join(",")+" sha256="+hash].filter(Boolean).join(" | ")};
        apply(JSON.stringify(next,null,2)); setOcr("");
      }}>Apply {draft.length} reviewed rows</button>
    </div>}
    {preview && hash && (!rows.length ? <p>Prepare a player pool with names and IDs first.</p> :
      <form key={hash + text} className="stack" onSubmit={e => {
        e.preventDefault();
        const data = new FormData(e.currentTarget);
        const index = Number(data.get("player"));
        const row = { ...rows[index] };
        const changed = [];
        for (const [key] of fields) {
          const value = data.get(key);
          if (typeof value === "string" && value !== "") {
            row[key] = Number(value);
            changed.push(key);
          }
        }
        if (!changed.length) return setError("Enter at least one visible value.");
        row.source = [row.source, "Hero11 manual " + changed.join(",") + " sha256=" + hash].filter(Boolean).join(" | ");
        setError("");
        apply(JSON.stringify(rows.map((p,i) => i === index ? row : p), null, 2));
      }}>
        <label>Player<select required name="player" defaultValue=""><option value="" disabled>Select player</option>
          {rows.map((p,i) => <option key={i} value={i}>{p.side} · {p.name} · {p.id}</option>)}
        </select></label>
        <div className="grid two">{fields.map(([key,label]) => <label key={key}>{label}
          <input type="number" min={key === "credits" ? 0.01 : 0} max={100} step="any" name={key} />
        </label>)}</div>
        <button className="btn" type="submit">Apply reviewed values to player</button>
      </form>)}
  </details>;
}
