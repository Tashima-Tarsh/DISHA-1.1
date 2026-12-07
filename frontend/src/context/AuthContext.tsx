import {
  CognitoUserPool,
  CognitoUser,
  AuthenticationDetails,
  CognitoUserSession,
  ICognitoUserPoolData,
  ICognitoUserData,
} from "amazon-cognito-identity-js";
import { createContext, useContext, useState, useEffect, useCallback } from "react";

const poolData: ICognitoUserPoolData = {
  UserPoolId: import.meta.env.VITE_COGNITO_USER_POOL_ID || "",
  ClientId: import.meta.env.VITE_COGNITO_APP_CLIENT_ID || "",
};

const userPool = new CognitoUserPool(poolData);

export interface AuthUser {
  sub: string;
  username: string;
  email?: string;
  token?: string;
}

interface AuthContextType {
  user: AuthUser | null;
  loading: boolean;
  authenticated: boolean;
  login: (username: string, password: string) => Promise<void>;
  logout: () => void;
  getIdToken: () => string | null;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);

  // Restore session from stored token on mount
  useEffect(() => {
    const restore = () => {
      const token = localStorage.getItem("cognito_id_token");
      const sub = localStorage.getItem("cognito_sub");
      const username = localStorage.getItem("cognito_username");
      const email = localStorage.getItem("cognito_email");
      if (token && sub && username) {
        setUser({ sub, username, email: email || undefined, token });
      }
      setLoading(false);
    };
    restore();
  }, []);

  const getIdToken = useCallback((): string | null => {
    return localStorage.getItem("cognito_id_token");
  }, []);

  const login = useCallback(
    async (username: string, password: string) => {
      const userData: ICognitoUserData = { Username: username, Pool: userPool };
      const cognitoUser = new CognitoUser(userData);
      const authDetails = new AuthenticationDetails({ Username: username, Password: password });

      const session: CognitoUserSession = await new Promise((resolve, reject) => {
        cognitoUser.authenticateUser(authDetails, {
          onSuccess: (result: CognitoUserSession) => resolve(result),
          onFailure: (err: any) => reject(err),
          newPasswordRequired: () => {
            reject(new Error("New password required"));
          },
        });
      });

      const idToken = session.getIdToken().getJwtToken();
      // Decode JWT payload to extract sub/email (no verification needed client-side; server verifies)
      const payload = JSON.parse(atob(idToken.split(".")[1]));

      setUser({
        sub: payload.sub || username,
        username: payload["cognito:username"] || username,
        email: payload.email,
        token: idToken,
      });
      localStorage.setItem("cognito_id_token", idToken);
      localStorage.setItem("cognito_sub", payload.sub || username);
      localStorage.setItem("cognito_username", payload["cognito:username"] || username);
      localStorage.setItem("cognito_email", payload.email || "");
    },
    []
  );

  const logout = useCallback(() => {
    setUser(null);
    localStorage.removeItem("cognito_id_token");
    localStorage.removeItem("cognito_sub");
    localStorage.removeItem("cognito_username");
    localStorage.removeItem("cognito_email");
  }, []);

  const value: AuthContextType = {
    user,
    loading,
    authenticated: !!user,
    login,
    logout,
    getIdToken,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
