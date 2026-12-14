import { Auth0Provider, useAuth0 } from "@auth0/auth0-react";
import { createContext, type ReactNode, useContext, useEffect, useState } from "react";
import { fetchUserRole } from "../api/client";

export type AppRole = "superadmin" | "supervisor" | "ingesta" | "contador";

export interface AppUser {
  id: string;
  name: string;
  email: string;
  picture?: string;
  role: AppRole;
}

export interface AppAuthState {
  auth0Configured: boolean;
  isLoading: boolean;
  isAuthenticated: boolean;
  user: AppUser | null;
  error: string | null;
  login: () => void;
  signup: () => void;
  logout: () => void;
  enterPreviewMode: () => void;
}

const AUTH0_DOMAIN = (import.meta.env.VITE_AUTH0_DOMAIN ?? "").trim();
const AUTH0_CLIENT_ID = (import.meta.env.VITE_AUTH0_CLIENT_ID ?? "").trim();
const AUTH0_AUDIENCE = (import.meta.env.VITE_AUTH0_AUDIENCE ?? "").trim();
const IS_AUTH0_CONFIGURED = Boolean(AUTH0_DOMAIN && AUTH0_CLIENT_ID);

function parseEmailList(raw: string | undefined): Set<string> {
  return new Set(
    (raw ?? "")
      .split(",")
      .map((item) => item.trim().toLowerCase())
      .filter(Boolean)
  );
}

const SUPERADMIN_EMAILS = parseEmailList(import.meta.env.VITE_SUPERADMIN_EMAILS);
const INGESTION_EMAILS = parseEmailList(import.meta.env.VITE_INGESTION_EMAILS);

function translateAuthError(rawMessage: string | undefined): string | null {
  if (!rawMessage) {
    return null;
  }
  const lower = rawMessage.toLowerCase();
  if (lower.includes("invalid state")) {
    return "Tu sesión de inicio expiró o se abrió desde otra pestaña. Haz clic nuevamente en Iniciar sesión.";
  }
  if (lower.includes("access_denied") || lower.includes("cancelled") || lower.includes("canceled")) {
    return "Inicio de sesión cancelado. Puedes intentarlo de nuevo cuando gustes.";
  }
  if (lower.includes("login_required") || lower.includes("consent_required")) {
    return "Necesitas volver a iniciar sesión para continuar.";
  }
  if (lower.includes("network") || lower.includes("failed to fetch")) {
    return "No pudimos conectar con el servicio de acceso. Revisa tu conexión e inténtalo nuevamente.";
  }
  return "No se pudo completar el acceso en este momento. Intenta iniciar sesión nuevamente.";
}

function resolveUserRole(email: string, rawUser: Record<string, unknown>): AppRole {
  const claimRoles = rawUser["https://taxconfe.pe/roles"] ?? rawUser["roles"];
  if (Array.isArray(claimRoles)) {
    const lowerRoles = claimRoles.map((r) => String(r).toLowerCase());
    if (lowerRoles.includes("superadmin") || lowerRoles.includes("admin")) {
      return "superadmin";
    }
    if (lowerRoles.includes("supervisor")) {
      return "supervisor";
    }
    if (lowerRoles.includes("ingesta") || lowerRoles.includes("ingestion") || lowerRoles.includes("curador")) {
      return "ingesta";
    }
  }
  const normalized = email.trim().toLowerCase();
  if (normalized && SUPERADMIN_EMAILS.has(normalized)) {
    return "superadmin";
  }
  if (normalized && INGESTION_EMAILS.has(normalized)) {
    return "ingesta";
  }
  return "contador";
}

const AppAuthContext = createContext<AppAuthState | null>(null);

function Auth0ConnectedBridge({ children }: { children: ReactNode }) {
  const { isLoading, isAuthenticated, user, error, loginWithRedirect, logout } = useAuth0();
  const [dbRole, setDbRole] = useState<AppRole | null>(null);

  useEffect(() => {
    let active = true;
    if (!isAuthenticated || !user?.email) {
      setDbRole(null);
      return;
    }
    void fetchUserRole(user.email)
      .then((res) => {
        if (active) {
          setDbRole(res.role);
        }
      })
      .catch(() => {
        if (active) {
          setDbRole(null);
        }
      });
    return () => {
      active = false;
    };
  }, [isAuthenticated, user?.email]);

  useEffect(() => {
    if (error && error.message.toLowerCase().includes("invalid state")) {
      window.history.replaceState({}, document.title, window.location.pathname);
    }
  }, [error]);

  const fallbackRole = user
    ? resolveUserRole(user.email ?? "", user as Record<string, unknown>)
    : "contador";

  const mappedUser: AppUser | null =
    isAuthenticated && user
      ? {
          id: user.sub ?? user.email ?? "usuario_auth0",
          name: user.name ?? user.email ?? "Contador",
          email: user.email ?? "",
          picture: user.picture,
          role: dbRole ?? fallbackRole
        }
      : null;

  const value: AppAuthState = {
    auth0Configured: true,
    isLoading,
    isAuthenticated,
    user: mappedUser,
    error: translateAuthError(error?.message),
    login: () => {
      void loginWithRedirect({
        authorizationParams: {
          prompt: "login",
          ui_locales: "es"
        }
      });
    },
    signup: () => {
      void loginWithRedirect({
        authorizationParams: {
          prompt: "login",
          screen_hint: "signup",
          ui_locales: "es"
        }
      });
    },
    logout: () => {
      logout({
        logoutParams: {
          returnTo: window.location.origin
        }
      });
    },
    enterPreviewMode: () => {
      void loginWithRedirect({
        authorizationParams: {
          ui_locales: "es"
        }
      });
    }
  };

  return <AppAuthContext.Provider value={value}>{children}</AppAuthContext.Provider>;
}

function LocalPreviewBridge({ children }: { children: ReactNode }) {
  const [entered, setEntered] = useState(false);

  const value: AppAuthState = {
    auth0Configured: false,
    isLoading: false,
    isAuthenticated: entered,
    user: entered
      ? {
          id: "contador_demo",
          name: "Contador Especialista",
          email: "modo.preview@taxconfe.pe",
          role: "superadmin"
        }
      : null,
    error: null,
    login: () => setEntered(true),
    signup: () => setEntered(true),
    logout: () => setEntered(false),
    enterPreviewMode: () => setEntered(true)
  };

  return <AppAuthContext.Provider value={value}>{children}</AppAuthContext.Provider>;
}

export function AppAuthProvider({ children }: { children: ReactNode }) {
  if (!IS_AUTH0_CONFIGURED) {
    return <LocalPreviewBridge>{children}</LocalPreviewBridge>;
  }

  return (
    <Auth0Provider
      domain={AUTH0_DOMAIN}
      clientId={AUTH0_CLIENT_ID}
      cacheLocation="memory"
      useRefreshTokens={true}
      authorizationParams={{
        redirect_uri: window.location.origin,
        ui_locales: "es",
        ...(AUTH0_AUDIENCE ? { audience: AUTH0_AUDIENCE } : {})
      }}
    >
      <Auth0ConnectedBridge>{children}</Auth0ConnectedBridge>
    </Auth0Provider>
  );
}

export function useAppAuth(): AppAuthState {
  const ctx = useContext(AppAuthContext);
  if (!ctx) {
    throw new Error("useAppAuth debe usarse dentro de AppAuthProvider");
  }
  return ctx;
}
