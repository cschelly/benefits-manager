"use client"
import { usePathname } from "next/navigation"
export function TemplateNotice() {
  const path = usePathname()
  if (path.startsWith("/benefits")) return null
  return <div className="border-y bg-muted/40 px-6 py-2 text-xs text-muted-foreground">Template preview · Fictional data · Banking actions are demonstrations only</div>
}
