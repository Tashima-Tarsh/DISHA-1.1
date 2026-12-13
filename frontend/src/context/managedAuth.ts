const authOrigin = String(import.meta.env.VITE_CRICKET_LOGIN_ORIGIN || "");
const clientId = String(import.meta.env.VITE_CRICKET_CLIENT_ID || "");
const redirect = () => window.location.origin + "/";
const bytes = (b: Uint8Array) => btoa(String.fromCharCode(...b)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const random = () => bytes(crypto.getRandomValues(new Uint8Array(32)));
export type Session = { token: string; expires: number };


export async function signIn() {
  if (!authOrigin.startsWith("https://") || !clientId) throw new Error("Managed login is not configured.");
  const verifier = random(), state = random();
  const challenge = bytes(new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(verifier))));
  sessionStorage.setItem("disha-pkce", JSON.stringify({ verifier, state }));
  const query = new URLSearchParams({ client_id: clientId, response_type: "code", redirect_uri: redirect(), scope: "openid email", code_challenge_method: "S256", code_challenge: challenge, state });
  window.location.assign(authOrigin + "/oauth2/authorize?" + query);
}
async function exchangeCode(): Promise<Session | null> {
  const query = new URLSearchParams(location.search);
  if (!query.has("code") && !query.has("error")) return null;
  const raw = sessionStorage.getItem("disha-pkce");
  sessionStorage.removeItem("disha-pkce");
  history.replaceState(null, "", "/");
  if (query.has("error") || !raw) throw new Error("Sign-in was not completed. Please sign in again.");
  const saved = JSON.parse(raw);
  if (!query.get("state") || saved.state !== query.get("state") || typeof saved.verifier !== "string") throw new Error("Sign-in state mismatch.");
  const res = await fetch(authOrigin + "/oauth2/token", {
    method: "POST", credentials: "omit", cache: "no-store",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({ grant_type: "authorization_code", client_id: clientId, code: query.get("code")!, redirect_uri: redirect(), code_verifier: saved.verifier })
  });
  if (!res.ok) throw new Error("Sign-in token exchange failed.");
  const data = await res.json();
  if (typeof data.id_token !== "string" || !Number.isFinite(data.expires_in) || data.expires_in <= 0) throw new Error("Invalid sign-in response.");
  return { token: data.id_token, expires: Date.now() + data.expires_in * 1000 };
}

let exchange: Promise<Session | null> | undefined;
export function restoreSession() { return exchange ||= exchangeCode(); }
export function signOut() {
  if (!authOrigin.startsWith("https://") || !clientId) throw new Error("Managed login is not configured.");
  location.assign(authOrigin + "/logout?" + new URLSearchParams({client_id: clientId, logout_uri: redirect()}));
}
