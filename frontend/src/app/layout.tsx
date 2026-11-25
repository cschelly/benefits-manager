import type { Metadata } from "next";

import { ThemeProvider } from "next-themes";
import { TooltipProvider } from "@/components/ui/tooltip";
import "./globals.css";
import { PrivacyGuard } from "@/components/privacy-guard";





export const metadata: Metadata = {
  title: "Benefits Manager",
  description: "Your cards, source-backed reward comparisons, and expiring offers.",
  robots: { index: false, follow: false },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      className="h-full antialiased font-sans"
      suppressHydrationWarning
    >
      <body className="min-h-full flex flex-col">
        <ThemeProvider attribute="class" defaultTheme="system" enableSystem disableTransitionOnChange>
          <TooltipProvider><PrivacyGuard />{children}</TooltipProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}
