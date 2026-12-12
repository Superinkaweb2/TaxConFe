interface ImportMetaEnv {
  readonly VITE_API_BASE_URL?: string;
  readonly VITE_AUTH0_DOMAIN?: string;
  readonly VITE_AUTH0_CLIENT_ID?: string;
  readonly VITE_AUTH0_AUDIENCE?: string;
  readonly VITE_SUPERADMIN_EMAILS?: string;
  readonly VITE_INGESTION_EMAILS?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
