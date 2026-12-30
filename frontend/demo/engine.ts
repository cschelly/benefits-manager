/*
 * The public demo's copy of the Python app (records.py, calculator.py, service.py and merchant_search.py),
 * so it can run in the browser. check-parity.mjs compares the two on random cases.
 * Money is whole-number BigInt arithmetic, in millionths, so nothing is ever rounded by floating point.
 */
import { sensitive } from "../src/lib/privacy.ts"

export type Value = string | boolean | null
export type Terms = Record<string, Value>
export type Card = { id: number; name: string; issuer: string }
export type Kind = "rule" | "offer"
export type Entry = { id: number; card_id: number; kind: Kind; data: Terms }
export type Flagged = Entry & { flags: string[] }
export type Data = { cards: Card[]; records: Entry[]; next: number }
type Usage = { used?: unknown; activated?: unknown; eligible?: unknown }

export class InputError extends Error {}

// ---------- validation (privacy.py and records.py) ----------
const chars = (text: string) => [...text].length

export function safeText(value: unknown, maximum = 120): string {
  if (typeof value !== "string") throw new InputError("Expected text")
  const text = value.normalize("NFKC").trim()
  if (!text || chars(text) > maximum) throw new InputError("Text is empty or too long")
  if (/[^\P{C}\n\t]/u.test(text)) throw new InputError("Unsupported text characters")
  if (sensitive(text)) throw new InputError("Remove sensitive payment information before submitting")
  return text
}

export function decimalText(value: unknown, maximum = "1000000"): string {
  if (typeof value !== "string" || value.length > 24) throw new InputError("Use a decimal string")
  if (/^-[0-9.]*[1-9]/.test(value.trim())) throw new InputError("Decimal outside supported range")
  const match = /^([0-9]*)(?:\.([0-9]*))?$/.exec(value.trim())
  if (!match || !(match[1] || match[2])) throw new InputError("Invalid decimal")
  const whole = match[1].replace(/^0+(?=\d)/, "") || "0", fraction = match[2] || ""
  if (fraction.length > 6) throw new InputError("Too many decimal places")
  const text = fraction ? `${whole}.${fraction}` : whole
  if (micro(text) > micro(maximum)) throw new InputError("Decimal outside supported range")
  return text
}

function isoDate(value: unknown): string {
  const time = typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value) ? Date.parse(`${value}T00:00:00Z`) : NaN
  if (Number.isNaN(time) || new Date(time).toISOString().slice(0, 10) !== value) throw new InputError("Use an ISO calendar date")
  return value as string
}

function sourceUrl(value: unknown): string {
  const text = safeText(value, 2048)
  let url: URL | undefined
  try { url = new URL(text) } catch { /* reported below */ }
  if (!url || url.protocol !== "https:" || !url.hostname || url.username || url.password) throw new InputError("Provide an HTTPS source URL without credentials")
  return text
}

export function cardFields(payload: unknown): { name: string; issuer: string } {
  const input = (payload ?? {}) as Record<string, unknown>
  const name = safeText(input.name), issuer = safeText(input.issuer)
  if (/\p{N}/u.test(name + issuer)) throw new InputError("Use card names and issuers without digits")
  if (/[\n\t]/.test(name + issuer)) throw new InputError("Card names and issuers must use a single line")
  return { name, issuer }
}

const COMMON = ["source_url", "effective_date", "last_checked_date", "earning_cap", "cap_period", "cap_known", "activation_required", "activation_details"]
const FIELDS = { rule: [...COMMON, "category", "rate", "base_rate"], offer: [...COMMON, "title", "merchant", "expires_on", "terms"] }

export function validateRecord(kind: Kind, payload: Terms): Terms {
  const fields = FIELDS[kind]
  if (!fields || !payload || fields.some((key) => !(key in payload)) || Object.keys(payload).some((key) => !fields.includes(key) && !(kind === "rule" && key === "eligibility_details")))
    throw new InputError("Record fields do not match the required schema")
  const result: Terms = { ...payload }
  if ("eligibility_details" in payload) result.eligibility_details = safeText(payload.eligibility_details, 2000)
  result.source_url = sourceUrl(payload.source_url)
  result.effective_date = payload.effective_date === null ? null : isoDate(payload.effective_date)
  result.last_checked_date = isoDate(payload.last_checked_date)
  if (typeof payload.cap_known !== "boolean" || !(payload.activation_required === null || typeof payload.activation_required === "boolean"))
    throw new InputError("Invalid cap or activation state")
  result.activation_details = safeText(payload.activation_details, 2000)
  if (payload.earning_cap !== null) {
    result.earning_cap = decimalText(payload.earning_cap)
    result.cap_period = safeText(payload.cap_period)
    if (!payload.cap_known) throw new InputError("Unknown caps cannot have a confirmed amount")
  } else if (payload.cap_period !== null) throw new InputError("A cap period requires a cap amount")
  if (kind === "rule") {
    result.category = safeText(payload.category).toLowerCase()
    result.rate = decimalText(payload.rate, "1")
    result.base_rate = decimalText(payload.base_rate, "1")
    if (micro(result.base_rate) > micro(result.rate)) throw new InputError("Base rate cannot exceed category rate")
  } else {
    result.title = safeText(payload.title)
    result.merchant = safeText(payload.merchant)
    result.terms = safeText(payload.terms, 4000)
    result.expires_on = payload.expires_on === null ? null : isoDate(payload.expires_on)
    if (result.expires_on && result.effective_date && result.expires_on < result.effective_date) throw new InputError("Expiry precedes the effective date")
  }
  return result
}

// ---------- dates and flags ----------
const day = (date: Value) => Date.parse(`${date}T00:00:00Z`) / 86400000
const sorted = (values: Iterable<string>) => [...new Set(values)].sort()

function dateFlags(data: Terms, today: string): string[] {
  const flags: string[] = [], checked = String(data.last_checked_date)
  if (day(today) - day(checked) > 90) flags.push("stale")
  if (checked > today) flags.push("future check date")
  if (data.effective_date === null) flags.push("unknown effective date")
  else if (String(data.effective_date) > today) flags.push("not yet effective")
  return flags
}

const terms = (data: Terms) => JSON.stringify(Object.entries(data).filter(([key]) => key !== "source_url" && key !== "last_checked_date").sort(([a], [b]) => (a < b ? -1 : 1)))

/** Marks stale, expired and conflicting records. Nothing is dropped. */
export function flagRecords(records: Entry[], today: string): Flagged[] {
  return records.map((record) => {
    const flags = dateFlags(record.data, today), { data, kind } = record
    if (kind === "offer") {
      if (data.expires_on === null) flags.push("unknown expiry")
      else if (String(data.expires_on) < today) flags.push("expired")
    }
    const identity = kind === "rule" ? ["category"] : ["merchant", "title"]
    if (records.some((other) => other.kind === kind && other.card_id === record.card_id && identity.every((key) => other.data[key] === data[key]) && terms(other.data) !== terms(data))) flags.push("conflict")
    return { ...record, flags }
  })
}

// ---------- arithmetic (calculator.py) ----------
function micro(text: Value): bigint {
  const [whole, fraction = ""] = String(text).split(".")
  return BigInt(whole) * 1000000n + BigInt(fraction.padEnd(6, "0"))
}
/** Millionths x millionths, rounded half up to whole cents. */
const cents = (product: bigint) => (product + 5000000000n) / 10000000000n
const money = (value: bigint) => `${value / 100n}.${String(value % 100n).padStart(2, "0")}`
const max = (values: bigint[]) => values.reduce((a, b) => (b > a ? b : a))
const min = (values: bigint[]) => values.reduce((a, b) => (b < a ? b : a))

function reward(data: Terms, amount: bigint, used: bigint, activated: boolean, matches: boolean): bigint {
  const rate = micro(data.rate), base = micro(data.base_rate)
  let bonus = amount
  if (data.earning_cap !== null) {
    const left = micro(data.earning_cap) - used
    bonus = left < 0n ? 0n : left < amount ? left : amount
  }
  if (!matches || (data.activation_required !== false && !activated)) bonus = 0n
  return cents(bonus * rate + (amount - bonus) * base)
}

// ---------- questions (service.py and merchant_search.py) ----------
const word = (pattern: string) => new RegExp(`(?<![\\p{L}\\p{N}_])(?:${pattern})(?![\\p{L}\\p{N}_])`, "iu")
const literal = (text: string) => text.replace(/[\\^$.*+?()[\]{}|/]/g, "\\$&")
const ALIASES: Record<string, string> = {
  groceries: "grocer(?:y|ies)|supermarkets?", dining: "dining|restaurants?", drugstores: "drugstores?|pharmac(?:y|ies)", streaming: "streaming",
  entertainment: "entertainment", "gas stations": "gas(?: stations?)?|gasoline", "ev charging": "ev charging",
}
const STOP = new Set("which card should i use for at on the a an my purchase buy buying shop shopping best rewards offer offers promo promos get me with to do does have".split(" "))

function matchingOffers(question: string | null, cards: Map<number, Card>, records: Flagged[]) {
  const tokens = ((question ?? "").toLowerCase().match(/[\p{L}\p{N}_]+/gu) ?? []).filter((token) => !STOP.has(token))
  if (!tokens.length) return []
  const patterns = tokens.map((token) => word(literal(token)))
  return records.filter((r) => r.kind === "offer" && patterns.every((p) => p.test(`${r.data.merchant} ${r.data.title} ${r.data.terms}`))).map((r) => ({
    key: `offer-${r.id}`, card: named(cards.get(r.card_id)!), title: r.data.title, excerpts: [r.data.terms], checked_on: r.data.last_checked_date,
    source_label: r.data.source_url, href: r.data.source_url, flags: r.flags, evidence: r.data, kind: "offer",
  }))
}

const named = ({ name, issuer }: Card) => ({ name, issuer })

function flagOrNull(value: unknown, message: string): boolean | null {
  if (value === null || value === undefined) return null
  if (typeof value !== "boolean") throw new InputError(message)
  return value
}

export function whichCard(data: Data, input: { amount: unknown; category?: unknown; question?: unknown; state?: Record<string, Usage> | null }, today: string) {
  const question = input.question ? safeText(input.question) : null
  const amountText = decimalText(input.amount), amount = micro(amountText)
  const category = input.category === null || input.category === undefined ? null : safeText(input.category).toLowerCase()
  const cards = new Map(data.cards.map((card) => [card.id, card]))
  const all = flagRecords(data.records, today), offers = matchingOffers(question, cards, all)
  const records = all.filter((r) => r.kind === "rule")

  const requested = question ? sorted([
    ...records.map((r) => String(r.data.category)).filter((name) => word(literal(name)).test(question)),
    ...Object.keys(ALIASES).filter((name) => word(ALIASES[name]).test(question)),
  ]) : []
  // A stated category is a scenario, never proof of how the issuer codes the merchant.
  const interpreted = category || (requested.length === 1 ? requested[0] : null)
  const note = question && category === null
    ? (requested.length ? `You asked about ${requested.join(", ")}. ` : "The merchant or purchase description does not establish issuer category coding. ") + "Confirm the merchant category to narrow this comparison. "
    : ""

  // Rules for the same card and category share one answer, as in the Python app.
  const spend = new Map<string, bigint>(), activation = new Map<string, boolean>(), eligibility = new Map<string, boolean>()
  const key = (r: Flagged) => JSON.stringify([r.card_id, r.data.category])
  for (const record of records) {
    const usage = input.state?.[String(record.id)] ?? {}
    const eligible = flagOrNull(usage.eligible, "Eligibility must be true or false")
    if (eligible !== null) eligibility.set(key(record), eligible)
    if (usage.used !== null && usage.used !== undefined) spend.set(key(record), micro(decimalText(usage.used)))
    const activated = flagOrNull(usage.activated, "Activation must be true or false")
    if (activated !== null) activation.set(key(record), activated)
  }

  const numeric = (d: Terms) => JSON.stringify([String(micro(d.rate)), String(micro(d.base_rate)), d.earning_cap === null ? null : String(micro(d.earning_cap)), d.cap_period, d.activation_required, d.cap_known, d.eligibility_details ?? null])
  const results = records.map((record) => {
    const { data: rule } = record, id = key(record), conditions: string[] = []
    const flags = dateFlags(rule, today)
    if (records.some((other) => key(other) === id && numeric(other.data) !== numeric(rule))) flags.push("conflict")
    const flat = micro(rule.rate) === micro(rule.base_rate), everywhere = rule.category === "all purchases"
    let matches = flat || everywhere ? [true] : interpreted !== null ? [interpreted === rule.category] : [false, true]
    if (interpreted === null && !flat && !everywhere) conditions.push("Confirm merchant category coding")
    const used = spend.get(id)
    let usage = [used ?? 0n]
    if (rule.earning_cap !== null && used === undefined) {
      usage = [0n, micro(rule.earning_cap)]
      conditions.push(`Confirm remaining cap for ${rule.cap_period}`)
    }
    if (!rule.cap_known) conditions.push("Confirm earning cap and period")
    let active = [activation.get(id) ?? false]
    if (rule.activation_required === null || (rule.activation_required && !activation.has(id))) {
      active = [false, true]
      conditions.push(rule.activation_required === null ? "Confirm activation requirements" : "Confirm activation")
    }
    if (rule.eligibility_details) {
      const status = eligibility.get(id)
      if (status === undefined) {
        matches = [false, ...matches]
        conditions.push(String(rule.eligibility_details))
      } else if (!status) matches = [false]
    }
    // Unknown answers give a range, never an assumed best case.
    const values = usage.flatMap((u) => active.flatMap((a) => matches.map((m) => reward(rule, amount, u, a, m))))
    if (!rule.cap_known) values.push(cents(amount * micro(rule.base_rate)))
    return { record, minimum: min(values), maximum: max(values), conditions, flags }
  })

  const covered = new Set(records.map((r) => r.card_id))
  const missing = data.cards.filter((card) => !covered.has(card.id))
  let winner: Card | null = null
  for (const card of data.cards.filter((c) => covered.has(c.id))) {
    const mine = results.filter((r) => r.record.card_id === card.id)
    if (mine.some((r) => r.flags.length)) continue
    const guaranteed = max(mine.map((r) => r.minimum))
    if (results.every((r) => r.record.card_id === card.id || guaranteed > r.maximum)) winner = card
  }
  let conditional = winner === null || results.some((r) => r.conditions.length > 0)

  const rows = results.map((r) => ({
    record_id: r.record.id, card_id: r.record.card_id, card: named(cards.get(r.record.card_id)!), low: r.minimum, high: r.maximum,
    conditions: [...r.conditions, ...(category === null && interpreted && micro(r.record.data.rate) !== micro(r.record.data.base_rate) ? ["Confirm merchant category coding"] : [])],
    flags: sorted([...r.flags, ...r.record.flags]), evidence: r.record.data,
  }))
  if (missing.length || (category === null && interpreted) || (winner && rows.some((row) => row.card_id === winner!.id && row.flags.length))) winner = null
  conditional ||= winner === null

  const comparisons = data.cards.filter((card) => covered.has(card.id)).map((card) => {
    const entries = rows.filter((row) => row.card_id === card.id)
    const fitting = entries.filter((row) => interpreted === null || row.evidence.category === interpreted || row.evidence.category === "all purchases")
    const relevant = fitting.length ? fitting : entries
    return {
      card_id: card.id, card: named(card), low: max(entries.map((r) => r.low)), high: max(entries.map((r) => r.high)),
      conditions: sorted(relevant.flatMap((r) => r.conditions)), flags: sorted(entries.flatMap((r) => r.flags)), evidence: relevant.map((r) => r.evidence),
    }
  }).sort((a, b) => (a.low !== b.low ? (a.low > b.low ? -1 : 1) : a.high !== b.high ? (a.high > b.high ? -1 : 1) : a.card.name < b.card.name ? -1 : a.card.name > b.card.name ? 1 : 0))
  const eligible = comparisons.filter((r) => r.flags.every((flag) => flag === "unknown effective date"))
  const best = eligible.length ? max(eligible.map((r) => r.low)) : 0n
  const scope = missing.length ? `Comparing ${comparisons.length} of ${data.cards.length} cards using available cash-back rules. Points, miles and cards without supported rules are not ranked. ` : ""
  const amounts = <T extends { low: bigint; high: bigint }>({ low, high, ...rest }: T) => ({ ...rest, minimum: money(low), maximum: money(high) })

  return {
    matching_offers: offers, comparisons: comparisons.map(amounts), leaders: eligible.filter((r) => r.low === best && best > 0n).map((r) => r.card),
    interpreted_category: interpreted, winner: winner ? named(winner) : null, conditional, results: rows.map(amounts), amount: amountText, category,
    missing_rules: missing.map(named),
    message: (offers.length ? "Matching offers or source mentions are shown above. They are not included in cash-back totals; confirm applicability before choosing a card. " : "") + note + scope +
      (rows.length ? "Amounts assume the cited terms apply to your card. Review the conditions and sources below." : "No supported cash-back rules are available yet. Imported reference documents alone cannot calculate rewards."),
  }
}
