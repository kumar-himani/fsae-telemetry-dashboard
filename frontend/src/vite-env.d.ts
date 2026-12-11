/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Backend address for the deployed site. Leave unset while developing. */
  readonly VITE_API_URL?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
