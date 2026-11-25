"use client";

import { useEffect, useState } from "react";
import { sensitive } from "@/lib/privacy";

/** Covers the retained demo pages as well as the benefits workspace. */
export function PrivacyGuard() {
  const [blocked, setBlocked] = useState(false);
  useEffect(() => {
    const field = (target: EventTarget | null) =>
      target instanceof HTMLInputElement || target instanceof HTMLTextAreaElement ? target : null;
    const reject = (event: Event) => {
      event.preventDefault();
      event.stopImmediatePropagation();
      setBlocked(true);
    };
    const paste = (event: ClipboardEvent) => {
      const target = field(event.target);
      if (!target) return;
      const text = event.clipboardData?.getData("text") || "";
      const next = target.value.slice(0, target.selectionStart ?? target.value.length)
        + text + target.value.slice(target.selectionEnd ?? target.value.length);
      if (sensitive(next)) reject(event);
    };
    const before = (event: Event) => {
      const input = event as InputEvent, target = field(input.target);
      if (!target || !input.data) return;
      const next = target.value.slice(0, target.selectionStart ?? target.value.length)
        + input.data + target.value.slice(target.selectionEnd ?? target.value.length);
      if (sensitive(next)) reject(event);
    };
    const input = (event: Event) => {
      const target = field(event.target);
      if (target && sensitive(target.value)) {
        target.value = "";
        reject(event);
      }
    };
    document.addEventListener("paste", paste, true);
    document.addEventListener("beforeinput", before, true);
    document.addEventListener("input", input, true);
    return () => {
      document.removeEventListener("paste", paste, true);
      document.removeEventListener("beforeinput", before, true);
      document.removeEventListener("input", input, true);
    };
  }, []);
  return blocked ? <div role="alert" className="fixed bottom-4 right-4 z-50 max-w-sm rounded-xl border bg-background p-4 text-sm shadow-lg">
    Sensitive input was blocked. Use only card names, issuers, and redacted terms.
    <button type="button" className="ml-3 underline" onClick={() => setBlocked(false)}>Dismiss</button>
  </div> : null;
}
