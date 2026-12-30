// Compares the demo's browser code with the real Python app on random cases: npm run check:demo
import assert from "node:assert/strict"
import { spawnSync } from "node:child_process"
import { flagRecords, InputError, validateRecord, whichCard } from "./engine.ts"

let state = Number(process.env.SEED ?? 20261230)
const random = () => { state = (state * 1664525 + 1013904223) >>> 0; return state / 2 ** 32 }
const pick = (list) => list[Math.floor(random() * list.length)]
const today = "2026-12-30"
const attempt = (action) => { try { return { ok: action() } } catch (error) { if (error instanceof InputError) return { error: error.message }; throw error } }
const plain = (value) => JSON.parse(JSON.stringify(value))

const names = ["Garden Rewards", "Everyday Rewards", "Skyline Dining", "Harbor Plus"]
const categories = ["groceries", "dining", "all purchases", "gas stations", "home & garden", "travel (portal)"]
const rates = [["0.05", "0.01"], ["0.02", "0.02"], ["0.020", "0.02"], ["0.04", "0.01"], ["0.033333", "0.012345"], ["0.015", "0.015"], ["1", "0"]]
const dates = ["2026-12-30", "2026-12-01", "2026-10-01", "2026-09-30", "2026-01-15", "2027-02-01"]
const cap = () => random() < 0.5 ? { earning_cap: null, cap_period: null, cap_known: random() < 0.8 } : { earning_cap: pick(["500", "25.50", "0", "1500.000001"]), cap_period: pick(["calendar month", "quarter"]), cap_known: true }
const common = () => ({ source_url: `https://${pick(["grove", "harbor"])}.invalid/terms`, effective_date: random() < 0.1 ? null : pick(dates), last_checked_date: random() < 0.7 ? "2026-12-20" : pick(dates), ...cap(), activation_required: pick([true, false, false, null]), activation_details: "Demo terms" })
const rule = () => { const [rate, base_rate] = pick(rates); return { ...common(), category: pick(categories), rate, base_rate, ...(random() < 0.2 ? { eligibility_details: pick(["Members only", "New accounts only"]) } : {}) } }
const offer = () => ({ ...common(), effective_date: null, title: pick(["10% back", "$5 back at Corner Cafe"]), merchant: pick(["Maple Market", "Corner Cafe"]), expires_on: pick([null, "2026-12-29", "2026-12-30", "2027-01-09"]), terms: pick(["Dining purchases only", "One grocery purchase, up to $8"]) })
const questions = [null, "", "Groceries", "Which card for a restaurant?", "Corner Cafe", "maple market", "groceries and gas", "home & garden", "travel (portal)", "gasoline", "Zürich café", "cvv 123", "best offer"]
const amounts = ["100.00", "0", "0.01", "33.335", "1234.567891", ".5", "5.", "007.10", "1000000", "1000000.01", "-5", "abc", "1.2345678", "", "19.99"]

const cases = Array.from({ length: 300 }, () => {
  const cards = names.slice(0, 1 + Math.floor(random() * 4)).map((name, i) => ({ id: i + 1, name, issuer: "Fictional Bank" }))
  const records = Array.from({ length: Math.floor(random() * 7) }, (_, i) => {
    const kind = random() < 0.75 ? "rule" : "offer"
    return { id: i + 1, card_id: pick(cards).id, kind, data: kind === "rule" ? rule() : offer() }
  })
  const asks = Array.from({ length: 6 }, () => ({
    amount: random() < 0.6 ? pick(amounts.slice(0, 5)) : pick(amounts), category: random() < 0.5 ? null : pick(categories), question: pick(questions),
    state: Object.fromEntries(records.filter((r) => r.kind === "rule" && random() < 0.6).map((r) => [String(r.id), { used: pick([null, "0", "480.25", "600"]), activated: pick([null, true, false]), eligible: pick([null, true, false]) }])),
  }))
  return { today, cards, records, asks }
})
const broken = [{ rate: "0.01", base_rate: "0.02" }, { rate: "1.5" }, { rate: 0.05 }, { source_url: "http://grove.invalid" }, { source_url: "https://me:pw@grove.invalid" }, { effective_date: "2026-02-30" }, { last_checked_date: null }, { earning_cap: "5", cap_period: null }, { earning_cap: null, cap_period: "month", cap_known: true }, { earning_cap: "5", cap_period: "month", cap_known: false }, { category: "  Dining  " }, { category: "" }, { category: "x".repeat(121) }, { activation_details: "Call 4111 1111 1111 1111" }, { extra: "1" }, { activation_required: "yes" }, { cap_known: null }]
const records = [...broken.map((change) => ({ kind: "rule", data: { ...rule(), ...change } })), { kind: "offer", data: { ...offer(), effective_date: "2027-01-10", expires_on: "2027-01-09" } }, { kind: "offer", data: rule() }]

const python = spawnSync(process.env.PYTHON ?? "../.venv/bin/python", ["demo/parity.py"], { input: JSON.stringify({ cases, records }), encoding: "utf8", maxBuffer: 1 << 28 })
assert.equal(python.status, 0, python.stderr || String(python.error))
const expected = JSON.parse(python.stdout)

let answered = 0, refused = 0
cases.forEach((item, i) => {
  assert.deepEqual(flagRecords(item.records, today).map((r) => r.flags), expected.cases[i].flags, `flags in case ${i}`)
  item.asks.forEach((ask, j) => {
    const mine = plain(attempt(() => whichCard({ cards: item.cards, records: item.records, next: 100 }, ask, today)))
    assert.deepEqual(mine, expected.cases[i].asks[j], `case ${i}, question ${j}: ${JSON.stringify(ask)}`)
    if (mine.ok) answered++; else refused++
  })
})
records.forEach((r, i) => assert.deepEqual(plain(attempt(() => validateRecord(r.kind, r.data))), expected.records[i], `record ${i}: ${JSON.stringify(broken[i])}`))
console.log(`Same results as the Python app: ${answered} comparisons, ${refused} refused inputs, ${records.length} bad records.`)
