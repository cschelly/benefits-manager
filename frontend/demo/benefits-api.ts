/*
 * The public demo's data layer. It answers the same requests as the Python server, but inside the
 * browser tab: nothing typed here is sent anywhere, and it is gone when the tab closes.
 */
import { cardFields, flagRecords, InputError, validateRecord, whichCard, type Data, type Kind, type Terms } from "./engine"

const KEY = "benefits-demo"
const date = (offset = 0) => {
  const d = new Date()
  d.setDate(d.getDate() + offset)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`
}

export const demo = true
export const sample = {
  text: "Juniper Books (a made-up shop): get 15% back on one purchase of $20 or more, up to $12 back. Activate the offer before you shop. Expires 30 days from today.",
  source_url: "https://harbor.invalid/juniper-books",
  date: date(),
}

/** Invented cards and terms. The .invalid addresses can never be real websites. */
function seed(): Data {
  const common = { effective_date: date(-30), last_checked_date: date(), earning_cap: null, cap_period: null, cap_known: true, activation_required: false, activation_details: "Made-up demo terms" }
  const records: [number, Kind, Terms][] = [
    [1, "rule", { ...common, source_url: "https://grove.invalid/terms", category: "groceries", rate: "0.05", base_rate: "0.01", earning_cap: "500", cap_period: "calendar month", activation_required: true, activation_details: "Activate the made-up grocery bonus" }],
    [2, "rule", { ...common, source_url: "https://harbor.invalid/terms", category: "all purchases", rate: "0.02", base_rate: "0.02" }],
    [3, "rule", { ...common, source_url: "https://summit.invalid/terms", category: "dining", rate: "0.04", base_rate: "0.01" }],
    [2, "offer", { ...common, source_url: "https://harbor.invalid/maple-market", title: "10% back at Maple Market", merchant: "Maple Market", expires_on: date(5), activation_required: true, activation_details: "Activate before shopping", terms: "10% back on one purchase at Maple Market, a made-up grocery store. Up to $8 back." }],
    [3, "offer", { ...common, source_url: "https://summit.invalid/corner-cafe", last_checked_date: date(-120), effective_date: date(-130), title: "$5 back at Corner Cafe", merchant: "Corner Cafe", expires_on: null, terms: "$5 back after spending $25 at Corner Cafe, a made-up restaurant." }],
  ]
  return {
    cards: [{ id: 1, name: "Garden Rewards", issuer: "Fictional Grove" }, { id: 2, name: "Everyday Rewards", issuer: "Fictional Harbor" }, { id: 3, name: "Skyline Dining", issuer: "Fictional Summit" }],
    records: records.map(([card_id, kind, data], i) => ({ id: i + 1, card_id, kind, data })),
    next: 100,
  }
}

let memory: Data | null = null
function load(): Data {
  if (memory) return memory
  try { memory = JSON.parse(sessionStorage.getItem(KEY) ?? "null") } catch { /* storage is blocked, so keep it in memory */ }
  return (memory ??= seed())
}
function save(data: Data) {
  memory = data
  try { sessionStorage.setItem(KEY, JSON.stringify(data)) } catch { /* as above */ }
}

function handle(path: string, body: Record<string, unknown>): unknown {
  const data = structuredClone(load())
  const known = (id: unknown) => {
    if (!data.cards.some((card) => card.id === id)) throw new InputError("Card not found")
    return id as number
  }
  switch (path) {
    case "state":
      return { cards: data.cards, records: flagRecords(data.records, date()), document_reviews: [], gmail_imports: [], token: "demo" }
    case "demo":
      save(seed())
      return { ok: true }
    case "cards": {
      const card = cardFields(body.card), id = body.id === null ? data.next++ : known(body.id)
      if (data.cards.some((c) => c.id !== id && c.name === card.name && c.issuer === card.issuer)) throw new InputError("This card is already listed")
      if (data.cards.length >= 50 && body.id === null) throw new InputError("The demo holds up to 50 cards")
      data.cards = body.id === null ? [...data.cards, { id, ...card }] : data.cards.map((c) => (c.id === id ? { id, ...card } : c))
      save(data)
      return { id, ...card }
    }
    case "cards/delete": {
      const id = known(body.id)
      save({ ...data, cards: data.cards.filter((c) => c.id !== id), records: data.records.filter((r) => r.card_id !== id) })
      return { ok: true }
    }
    case "records": {
      const card_id = known(body.card_id), kind = body.kind as Kind, record = validateRecord(kind, body.data as Terms)
      if (data.records.length >= 200) throw new InputError("The demo holds up to 200 records")
      const id = data.next++
      save({ ...data, records: [...data.records, { id, card_id, kind, data: record }] })
      return { id }
    }
    case "extract":
      if (String(body.text).trim() !== sample.text) throw new InputError("This demo has one prewritten draft, for the sample terms. For your own terms, choose Enter terms manually.")
      if (body.kind !== "offer") throw new InputError("The sample terms describe an offer. Choose Card-linked offer as the record type.")
      return {
        kind: "offer",
        data: {
          source_url: body.source_url, effective_date: body.effective_date, last_checked_date: body.last_checked_date, earning_cap: null, cap_period: null, cap_known: true,
          activation_required: true, activation_details: "Activate the offer before shopping", title: "15% back at Juniper Books", merchant: "Juniper Books", expires_on: date(30),
          terms: "15% back on one purchase of $20 or more, up to $12 back.",
        },
      }
    case "ask":
      return whichCard(data, body as Parameters<typeof whichCard>[1], date())
    default:
      throw new InputError("Not part of this demo")
  }
}

export const benefitsFetch: typeof fetch = async (input, init) => {
  try {
    return Response.json(handle(String(input).replace("/api/benefits/", ""), init?.body ? JSON.parse(String(init.body)) : {}))
  } catch (error) {
    return Response.json({ error: error instanceof InputError ? error.message : "Request could not be completed" }, { status: 400 })
  }
}
