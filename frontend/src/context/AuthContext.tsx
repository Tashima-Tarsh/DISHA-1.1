import { createContext, useContext, useState, useEffect, useCallback, type ReactNode } from "react";
import { signIn, signOut, restoreSession, type Session } from "./managedAuth";

export interface AuthUser { sub: string; username: string; email?: string; token?: string }
interface AuthContextType {
  user: AuthUser | null; loading: boolean; authenticated: boolean;
  login: () => Promise<void>; logout: () => void; getIdToken: () => string | null;
  error: string;
}
const AuthContext = createContext<AuthContextType | undefined>(undefined);
function readUser(session: Session): AuthUser {
  const part = session.token.split(".")[1];
  if (!part) throw new Error("Invalid ID token");
  const bytes = Uint8Array.from(atob(part.replace(/-/g, "+").replace(/_/g, "/").padEnd(Math.ceil(part.length / 4) * 4, "=")), c => c.charCodeAt(0));
  const data = JSON.parse(new TextDecoder().decode(bytes));
  if (typeof data.sub !== "string" || !data.sub || !Number.isFinite(data.exp) || data.exp * 1000 <= Date.now()) throw new Error("Invalid or expired ID token");
  return { sub: data.sub, username: data["cognito:username"] || data.sub, email: data.email, token: session.token };
}
export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(null);
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    restoreSession().then(s => {
      if (active && s) { const u = readUser(s); setUser(u); setSession(s); }
    }).catch(e => { if (active) setError(e instanceof Error ? e.message : "Sign-in failed"); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);
  useEffect(() => {
    if (!session) return;
    const timer = window.setTimeout(() => { setSession(null); setUser(null); }, Math.max(0, session.expires - Date.now()));
    return () => window.clearTimeout(timer);
  }, [session]);
  const logout = useCallback(() => { setUser(null); setSession(null); try { signOut(); } catch(e) { setError(e instanceof Error ? e.message : "Sign-out failed"); } }, []);
  const getIdToken = useCallback(() => session && Date.now() < session.expires ? session.token : null, [session]);
  return <AuthContext.Provider value={{ user, loading, authenticated: !!user && !!session, login: signIn, logout, getIdToken, error }}>{children}</AuthContext.Provider>;
}
export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
