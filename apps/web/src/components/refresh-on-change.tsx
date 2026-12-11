"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

import { CHANGED_EVENT } from "@/lib/api-client";

const PAUSE_MS = 400;

/**
 * Screens opened in the last seconds are kept in the browser's memory (D066).
 * After the person changes something, that memory is dropped and the current
 * screen is read again, so what they just did is not hidden by an older copy.
 */
export function RefreshOnChange() {
  const router = useRouter();
  useEffect(() => {
    let timer: number | undefined;
    function onChange() {
      window.clearTimeout(timer);
      // Several changes in a row (ticking a few boxes) make one refresh.
      timer = window.setTimeout(() => router.refresh(), PAUSE_MS);
    }
    window.addEventListener(CHANGED_EVENT, onChange);
    return () => {
      window.removeEventListener(CHANGED_EVENT, onChange);
      window.clearTimeout(timer);
    };
  }, [router]);
  return null;
}
