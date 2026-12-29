import { useEffect, useState } from "react";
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
  useEffect(() => {
    if (!file) return;
    const url = URL.createObjectURL(file);
    let active = true;
    setPreview(url);
    void file.arrayBuffer().then(bytes => crypto.subtle.digest("SHA-256", bytes)).then(digest => {
      if (active) setHash(Array.from(new Uint8Array(digest), b => b.toString(16).padStart(2, "0")).join(""));
    }).catch(() => { if (active) setError("Could not fingerprint image. Use HTTPS and retry."); });
    return () => { active = false; URL.revokeObjectURL(url); };
  }, [file]);

  let rows: Json[] = [];
  try {
    const parsed = JSON.parse(text);
    if (Array.isArray(parsed) && parsed.every(p => p?.id && p?.name)) rows = parsed;
  } catch { /* Keep the JSON editor available for corrections. */ }

  return <details>
    <summary>Review a Hero11 screenshot</summary>
    <p className="fine">The image stays in this browser. Enter only visible values for each player. Blank fields keep existing values. Check the contest size separately.</p>
    <input aria-label="Hero11 screenshot" type="file" accept="image/png,image/jpeg,image/webp" onChange={e => {
      const next = e.target.files?.[0];
      setHash(""); setPreview(""); setFile(undefined); setError("");
      if (!next) return;
      if (!["image/png","image/jpeg","image/webp"].includes(next.type) || next.size > 8000000)
        return setError("Choose a PNG, JPEG or WebP up to 8 MB.");
      setFile(next);
    }} />
    {error && <p role="alert">{error}</p>}
    {preview && <div style={{maxHeight:"42vh",overflow:"auto"}}>
      <img src={preview} alt="Hero11 values for manual review" style={{width:"100%"}} onError={() => { setFile(undefined); setPreview(""); setError("Unreadable screenshot."); }} />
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
