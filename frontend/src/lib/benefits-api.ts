/** How the benefits pages reach their data. The public demo swaps this file for demo/benefits-api.ts. */
export const demo = false
export const sample: { text: string; source_url: string; date: string } | null = null
export const benefitsFetch: typeof fetch = (input, init) => fetch(input, init)
