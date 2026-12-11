/**
 * The CRM opened as a Telegram Mini App (D063).
 *
 * Telegram puts its launch data into the address fragment of the page it opens
 * (`#tgWebAppData=…`) and listens for a few events from the page. Both are read
 * and sent here directly: Telegram's own script is not loaded, so no code from
 * another site runs inside the CRM.
 */

/** The signed launch data from the page's fragment; null outside Telegram. */
export function launchData(hash: string): string | null {
  const data = new URLSearchParams(hash.replace(/^#/, "")).get("tgWebAppData");
  return data && data.length <= 4096 ? data : null;
}

/**
 * Where to go after signing in: only a path of this site. Anything else — another
 * site, a scheme, a protocol-relative address — becomes the start page.
 */
export function safeTarget(to: string | null | undefined): string {
  if (!to || !to.startsWith("/") || to.startsWith("//") || to.includes("\\")) {
    return "/";
  }
  try {
    const url = new URL(to, "https://crm.invalid");
    if (url.origin !== "https://crm.invalid" || url.pathname === "/tg") {
      return "/";
    }
    return `${url.pathname}${url.search}`;
  } catch {
    return "/";
  }
}

type Bridge = {
  TelegramWebviewProxy?: { postEvent?: (type: string, data: string) => void };
  external?: { notify?: (message: string) => void };
};

/** Tell Telegram the page is ready and ask for the full height. Harmless elsewhere. */
export function announceReady(target: Bridge = window as unknown as Bridge): void {
  for (const type of ["web_app_ready", "web_app_expand"]) {
    try {
      if (typeof target.TelegramWebviewProxy?.postEvent === "function") {
        target.TelegramWebviewProxy.postEvent(type, "{}");
      } else if (typeof target.external?.notify === "function") {
        target.external.notify(JSON.stringify({ eventType: type, eventData: {} }));
      }
    } catch {
      // Not inside Telegram, or an old client: nothing to tell.
    }
  }
}
