import { Auth0Provider, useAuth0 } from "@auth0/auth0-react";
import { createContext, type ReactNode, useContext, useState } from "react";

export interface AppUser {
  id: string;
  name: string;
  email: string;
  picture?: string;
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

const AppAuthContext = createContext<AppAuthState | null>(null);

function Auth0ConnectedBridge({ children }: { children: ReactNode }) {
  const { isLoading, isAuthenticated, user, error, loginWithRedirect, logout } = useAuth0();

  const mappedUser: AppUser | null =
    isAuthenticated && user
      ? {
          id: user.sub ?? user.email ?? "usuario_auth0",
          name: user.name ?? user.email ?? "Contador",
          email: user.email ?? "",
          picture: user.picture
        }
      : null;

  const value: AppAuthState = {
    auth0Configured: true,
    isLoading,
    isAuthenticated,
    user: mappedUser,
    error: error?.message ?? null,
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
          email: "modo.preview@taxconfe.pe"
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
