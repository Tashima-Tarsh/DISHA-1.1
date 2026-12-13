import { useState, type FormEvent } from "react";
import { generateRegisteredTeam, saveRegisteredTeam, type RegisteredLineup } from "../registeredTeam";

const client = import.meta.env.VITE_COGNITO_CLIENT_ID;

export function RegisteredTeam() {
  const [team, setTeam] = useState<RegisteredLineup>();
  const [savedTeamId, setSavedTeamId] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function generate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const values = new FormData(form);
    const match = String(values.get("match")).trim();
    setTeam(undefined);
    setSavedTeamId("");
    setError("");
    if (!match || !/^[a-zA-Z0-9_:-]+$/.test(match)) {
      setError("Enter a valid registered match ID.");
      return;
    }
    setBusy(true);
    try {
      const auth = await fetch("https://cognito-idp.ap-southeast-2.amazonaws.com/", {
        method: "POST", redirect: "error",
        headers: { "Content-Type": "application/x-amz-json-1.1", "X-Amz-Target": "AWSCognitoIdentityProviderService.InitiateAuth" },
        body: JSON.stringify({
          ClientId: client, AuthFlow: "USER_PASSWORD_AUTH",
          AuthParameters: { USERNAME: values.get("email"), PASSWORD: values.get("password") },
        }),
      });
      const token = auth.ok && (await auth.json()).AuthenticationResult?.IdToken;
      if (!token) throw new Error("Cognito sign-in failed or another authentication step is required.");
      const generated = await generateRegisteredTeam(match, token);
      setTeam(generated);
      setSavedTeamId(await saveRegisteredTeam(match, generated, token));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unable to generate the team.");
    } finally {
      (form.elements.namedItem("password") as HTMLInputElement).value = "";
      setBusy(false);
    }
  }

  return <section className="mb-6 rounded-xl border border-slate-200 p-4">
    <h2 className="font-bold">Registered match · One GL team</h2>
    <p>Requires player projections, an attested toss and both confirmed XIs. Projections are estimates.</p>
    {!client ? <p>Cognito sign-in is not configured for this build.</p> :
      <form onSubmit={generate} onChange={() => { setTeam(undefined); setSavedTeamId(""); }} className="mt-3 flex flex-wrap gap-3">
        <input className="border rounded p-2" name="match" placeholder="Registered match ID" aria-label="Registered match ID" required disabled={busy}/>
        <input className="border rounded p-2" name="email" type="email" autoComplete="username" placeholder="Email" aria-label="Email" required disabled={busy}/>
        <input className="border rounded p-2" name="password" type="password" autoComplete="current-password" placeholder="Password" aria-label="Password" required disabled={busy}/>
        <button className="rounded bg-blue-600 p-2 text-white" disabled={busy}>{busy ? "Generating and saving…" : "Sign in, generate and save"}</button>
      </form>}
    {error && <p role="alert">{error}</p>}
    {savedTeamId && <p role="status">Saved and retrieved team {savedTeamId}.</p>}
    {team && <ol className="list-decimal pl-6">{team.players.map(p =>
      <li key={p.id}>{p.name} ({p.team}) {p.id === team.captain.id ? "Captain" : p.id === team.vice_captain.id ? "Vice-captain" : ""}</li>)}</ol>}
  </section>;
}
