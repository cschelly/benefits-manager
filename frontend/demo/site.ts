// Cloudflare's build of the main branch is the live demo. Other builds stay out of search results.
export const siteUrl = process.env.WORKERS_CI_BRANCH === "main" ? "https://benefits.christinamarie.dev" : undefined
export const title = "Benefits Manager demo: which card earns the most?"
export const description = "A demo of a card-rewards tool with made-up cards. It compares cash back with exact math, shows its sources, and gives a range when something is unknown."
export const codeUrl = "https://github.com/cschelly/benefits-manager"
export const projectUrl = "https://christinamarie.dev/projects/benefits-manager"
