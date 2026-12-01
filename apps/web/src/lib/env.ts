/** Server-side environment, validated when it is first needed. */
export function getApiInternalUrl(source: NodeJS.ProcessEnv = process.env): URL {
  const raw = source.API_INTERNAL_URL;
  if (!raw) {
    throw new Error("API_INTERNAL_URL is not set (see .env.example).");
  }

  let url: URL;
  try {
    url = new URL(raw);
  } catch {
    throw new Error("API_INTERNAL_URL is not a valid URL.");
  }
  if (url.protocol !== "http:" && url.protocol !== "https:") {
    throw new Error("API_INTERNAL_URL must use http or https.");
  }
  return url;
}

/**
 * Whether `X-Forwarded-For` of an incoming request was written by our own
 * reverse proxy and may be passed on to the API. Only the exact word `true`.
 */
export function forwardedForTrusted(source: NodeJS.ProcessEnv = process.env): boolean {
  return source.FORWARDED_FOR_TRUSTED === "true";
}

/**
 * A short caption that marks an installation which is not the real one, for
 * example "Тестовая версия". Empty on the production server: nothing is shown.
 */
export function getEnvironmentLabel(source: NodeJS.ProcessEnv = process.env): string | null {
  const label = (source.CRM_ENVIRONMENT_LABEL ?? "").trim().slice(0, 40);
  return label === "" ? null : label;
}
