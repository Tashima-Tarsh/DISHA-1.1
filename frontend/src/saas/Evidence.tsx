import { useState } from "react";
import type { ApiRequest, Json } from "./types";
import { Notice, PageHead, Status } from "./Shell";

export function Evidence({ request, readiness, analysis }: { request: ApiRequest; readiness: Json | null; analysis: Json | null }) {
  const [records, setRecords] = useState<Json | null>(null);
  const [selected, setSelected] = useState<Json | null>(null);
  const [recordId, setRecordId] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function load(path: string, setter: (value: Json) => void) {
    setBusy(true); setError("");
    try { setter(await request(path)); }
    catch (e) { setError(e instanceof Error ? e.message : "Unable to retrieve evidence"); }
    finally { setBusy(false); }
  }
  const rows = records?.records || records?.items || [];
  return <>
    <PageHead eyebrow="Traceability by design" title="Evidence & records" description="Inspect service readiness, saved research records and the raw evidence behind a decision. Public records are not independent certification." />
    <div className="grid split">
      <div className="stack">
        <section className="panel"><div className="panel-head"><div><h2>Service evidence</h2><p>Readiness and calibration boundaries.</p></div><Status tone="warn">Research</Status></div><pre className="code-block">{JSON.stringify(readiness, null, 2)}</pre></section>
        <section className="panel"><div className="panel-head"><div><h2>Latest analysis</h2><p>Current workspace model output.</p></div>{analysis?.storage?.record_id && <Status>{analysis.storage.record_id}</Status>}</div>{analysis ? <pre className="code-block">{JSON.stringify(analysis, null, 2)}</pre> : <div className="empty">No analysis in the current workspace.</div>}</section>
      </div>
      <section className="panel">
        <div className="panel-head"><div><h2>Saved research</h2><p>Retrieve public research records by ID.</p></div><button className="btn small" disabled={busy} onClick={() => void load("model/records", setRecords)}>Load records</button></div>
        <div className="form-grid" style={{ marginBottom: 14 }}><div className="field"><label htmlFor="record-id">Record ID</label><input id="record-id" value={recordId} onChange={e => setRecordId(e.target.value)} placeholder="32-character record ID" /></div><div className="field" style={{ alignContent: "end" }}><button className="btn" disabled={busy || !/^[a-f0-9]{32}$/.test(recordId)} onClick={() => void load(`model/record?${new URLSearchParams({ id: recordId })}`, setSelected)}>Retrieve record</button></div></div>
        {error && <Notice tone="error">{error}</Notice>}
        {busy && <div className="empty"><span className="spinner" />Retrieving saved evidence…</div>}
        {records && <div className="table-wrap"><table className="data-table"><thead><tr><th>Record</th><th>Type</th><th>Modified</th></tr></thead><tbody>{rows.map((record: Json) => <tr key={record.record_id}><td><button className="btn small" onClick={() => { setRecordId(record.record_id); void load(`model/record?${new URLSearchParams({ id: record.record_id })}`, setSelected); }}>{record.record_id}</button></td><td>{record.kind}</td><td>{record.last_modified || record.recorded_at || "—"}</td></tr>)}</tbody></table></div>}
        {records && !rows.length && <div className="empty">No saved public research records on this page.</div>}
        {selected && <details style={{ marginTop: 16 }} open><summary className="fine">Raw saved record · provenance included</summary><pre className="code-block">{JSON.stringify(selected, null, 2)}</pre></details>}
      </section>
    </div>
  </>;
}
