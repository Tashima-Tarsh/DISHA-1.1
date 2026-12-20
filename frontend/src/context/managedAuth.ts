const authOrigin = String(import.meta.env.VITE_CRICKET_LOGIN_ORIGIN || "");
const clientId = String(import.meta.env.VITE_CRICKET_CLIENT_ID || "");
const redirect = () => window.location.origin + "/";
const bytes = (b: Uint8Array) => btoa(String.fromCharCode(...b)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const random = () => bytes(crypto.getRandomValues(new Uint8Array(32)));
const REFRESH_KEY = "disha-refresh-v1";
export type Session = { token: string; expires: number; refreshToken?: string };

export function isExpiring(session: Session, marginMs = 30000): boolean {
  return session.expires <= Date.now() + marginMs;
}

function storeRefresh(token: string | undefined) {
  if (token) sessionStorage.setItem(REFRESH_KEY, token);
  else sessionStorage.removeItem(REFRESH_KEY);
}

export async function signIn() {
  if (!authOrigin.startsWith("https://") || !clientId) throw new Error("Managed login is not configured.");
  const verifier = random(), state = random();
  const challenge = bytes(new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(verifier))));
  sessionStorage.setItem("disha-pkce", JSON.stringify({ verifier, state }));
  const query = new URLSearchParams({ client_id: clientId, response_type: "code", redirect_uri: redirect(), scope: "openid", code_challenge_method: "S256", code_challenge: challenge, state });
  window.location.assign(authOrigin + "/oauth2/authorize?" + query);
}

async function tokenRequest(body: URLSearchParams): Promise<Session> {
  const res = await fetch(authOrigin + "/oauth2/token", { method: "POST", credentials: "omit", cache: "no-store", headers: { "Content-Type": "application/x-www-form-urlencoded" }, body });
  if (!res.ok) throw new Error("Sign-in token exchange failed.");
  const data = await res.json();
  if (typeof data.id_token !== "string" || !Number.isFinite(data.expires_in) || data.expires_in <= 0) throw new Error("Invalid sign-in response.");
  const refresh = typeof data.refresh_token === "string" ? data.refresh_token : body.get("refresh_token") || undefined;
  storeRefresh(refresh);
  return { token: data.id_token, expires: Date.now() + data.expires_in * 1000, refreshToken: refresh };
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
  return tokenRequest(new URLSearchParams({ grant_type: "authorization_code", client_id: clientId, code: query.get("code")!, redirect_uri: redirect(), code_verifier: saved.verifier }));
}

let exchange: Promise<Session | null> | undefined;
let refresh: Promise<Session | null> | undefined;
export function restoreSession() {
  return exchange ||= (async () => {
    const session = await exchangeCode();
    if (session) return session;
    const token = sessionStorage.getItem(REFRESH_KEY);
    if (!token) return null;
    return refreshSession();
  })();
}

export function refreshSession() {
  return refresh ||= (async () => {
    const token = sessionStorage.getItem(REFRESH_KEY);
    if (!token) return null;
    try {
      return await tokenRequest(new URLSearchParams({ grant_type: "refresh_token", client_id: clientId, refresh_token: token }));
    } catch {
      storeRefresh(undefined);
      return null;
    } finally {
      refresh = undefined;
    }
  })();
}

export function signOut() {
  storeRefresh(undefined);
  sessionStorage.removeItem("disha-pkce");
  if (!authOrigin.startsWith("https://") || !clientId) throw new Error("Managed login is not configured.");
  location.assign(authOrigin + "/logout?" + new URLSearchParams({ client_id: clientId, logout_uri: redirect() }));
}
