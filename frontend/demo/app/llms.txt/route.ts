import { codeUrl, description, projectUrl, title } from "../../site"

export const dynamic = "force-static"
export function GET() {
  return new Response(`# ${title}\n\n> ${description}\n\nEvery card, issuer and offer in the demo is invented. It runs entirely in the browser.\n\n- [About the project](${projectUrl})\n- [Code](${codeUrl})\n`, { headers: { "Content-Type": "text/plain; charset=utf-8" } })
}
