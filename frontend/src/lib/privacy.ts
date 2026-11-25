/** Reject sensitive shapes before they enter inputs or API payloads. */
export function sensitive(value: string): boolean {
  const normalized = value.normalize("NFKC");
  return /(?:\p{Nd}[\s\p{P}\p{S}_]*){12,}/u.test(normalized)
    || /\b(cvv|cvc|cid|pin|password|passcode|security\s+code|card\s+number|account\s+number)\b/i.test(normalized);
}
