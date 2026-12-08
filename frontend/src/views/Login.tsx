import { useState } from "react";
import { useAuth } from "../context/AuthContext";
export function Login({ onLogin }: { onLogin: () => void }) {
  const { login, error: sessionError } = useAuth();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function begin() {
    setBusy(true); setError("");
    try { await login(); onLogin(); }
    catch(e) { setError(e instanceof Error ? e.message : "Sign-in failed"); }
    finally { setBusy(false); }
  }
  return <main className="min-h-screen flex items-center justify-center bg-slate-950 text-white p-6">
    <section className="max-w-md rounded-xl border border-slate-700 bg-slate-900 p-6">
      <h1 className="text-xl font-bold">Cricket intelligence — Sign in</h1>
      <p className="my-4 text-slate-300">Use your provisioned Cognito account through managed sign-in.</p>
      {(error || sessionError) && <p role="alert" className="text-rose-300">{error || sessionError}</p>}
      <button disabled={busy} onClick={() => void begin()} className="mt-4 rounded-lg bg-emerald-400 px-4 py-2 text-slate-950 font-semibold disabled:opacity-50">Continue to secure sign-in</button>
    </section>
  </main>;
}
