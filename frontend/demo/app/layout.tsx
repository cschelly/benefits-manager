import type { Metadata } from "next"
import { ThemeProvider } from "next-themes"
import { PrivacyGuard } from "@/components/privacy-guard"
import { ThemeToggle } from "@/components/theme-toggle"
import { SidebarInset, SidebarProvider, SidebarTrigger } from "@/components/ui/sidebar"
import { TooltipProvider } from "@/components/ui/tooltip"
import { DemoSidebar } from "../sidebar"
import { description, siteUrl, title } from "../site"
import "./globals.css"

export const metadata: Metadata = {
  metadataBase: siteUrl ? new URL(siteUrl) : null,
  title, description,
  robots: { index: Boolean(siteUrl), follow: true },
  openGraph: { title, description, type: "website", locale: "en_US", siteName: "Benefits Manager demo", url: siteUrl },
  twitter: { card: "summary_large_image", title, description },
}

export default function DemoLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className="h-full antialiased font-sans" suppressHydrationWarning>
      <body className="min-h-full flex flex-col">
        <ThemeProvider attribute="class" defaultTheme="system" enableSystem disableTransitionOnChange>
          <TooltipProvider>
            <PrivacyGuard />
            <SidebarProvider>
              <DemoSidebar />
              <SidebarInset>
                <header className="flex min-h-16 shrink-0 items-center gap-3 px-4 py-2">
                  <SidebarTrigger className="-ml-1" />
                  <p className="flex-1 text-sm text-muted-foreground"><strong className="font-medium text-foreground">Demo.</strong> Every card and offer is made up. What you type stays in this browser tab.</p>
                  <ThemeToggle />
                </header>
                <main className="flex flex-1 flex-col">{children}</main>
              </SidebarInset>
            </SidebarProvider>
          </TooltipProvider>
        </ThemeProvider>
      </body>
    </html>
  )
}
