const backend = "http://127.0.0.1:8765"
const allowed = new Set(["gmail/accept", "cards", "cards/delete", "demo", "records", "extract", "ask", "document-text", "extract-document"])
const headers = { "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff" }

async function forward(request: Request, context: { params: Promise<{ path: string[] }> }) {
  const host = request.headers.get("host") || ""
  if (!/^(localhost|127\.0\.0\.1):\d+$/.test(host)) return Response.json({ error: "Local access only" }, { status: 403, headers })
  const origin = request.headers.get("origin")
  if (origin && origin !== `http://${host}`) return Response.json({ error: "Unsupported origin" }, { status: 403, headers })
  const { path } = await context.params
  const route = path.join("/")
  if (request.method === "GET" ? route !== "state" : !allowed.has(route)) return Response.json({ error: "Not found" }, { status: 404, headers })
  try {
    let body: string | undefined
    if (request.method === "POST") {
      if (request.headers.get("content-type") !== "application/json") return Response.json({ error: "Expected JSON" }, { status: 400, headers })
      const reader = request.body?.getReader()
      const chunks: Uint8Array[] = []
      let length = 0
      if (!reader) throw Error("Missing body")
      for (;;) {
        const chunk = await reader.read()
        if (chunk.done) break
        length += chunk.value.length
        if (length > (route === "document-text" ? 8 * 1024 * 1024 : route === "extract-document" ? 180000 : 24000)) { await reader.cancel(); return Response.json({ error: "Request too large" }, { status: 413, headers }) }
        chunks.push(chunk.value)
      }
      body = Buffer.concat(chunks).toString("utf8")
    }
    const response = await fetch(`${backend}/api/${route}`, {
      method: request.method, body, cache: "no-store", redirect: "error",
      headers: { "Content-Type": "application/json", "Origin": backend, "X-App-Token": request.headers.get("x-app-token") || "" },
      signal: AbortSignal.timeout(55000),
    })
    return new Response(await response.text(), { status: response.status, headers: { ...headers, "Content-Type": "application/json" } })
  } catch {
    return Response.json({ error: "The local benefits backend is unavailable. Start python3 server.py on port 8765." }, { status: 503, headers })
  }
}
export const GET = forward
export const POST = forward
