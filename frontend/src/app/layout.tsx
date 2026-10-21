import type { Metadata } from "next";
import { headers } from "next/headers";
import "@fontsource-variable/inter/wght.css";
import "@fontsource/bodoni-moda/500.css";
import "@fontsource-variable/jost/wght.css";
import "./globals.css";
import { ThemeScript } from "@/components/theme-script";
import { I18nProvider } from "@/components/i18n-provider";

export const metadata: Metadata = {
  title: "Ilm AI — Turn one source into understanding",
  description: "Upload learning material and turn it into cited answers, focused quizzes, study plans, and shared group discussions.",
};

export default async function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  // Set by src/middleware.ts; the inline theme script must carry it to run.
  const nonce = (await headers()).get("x-nonce") ?? undefined;
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <ThemeScript nonce={nonce} />
      </head>
      <body
        className="font-sans min-h-screen bg-background text-foreground antialiased"
      >
        <I18nProvider>{children}</I18nProvider>
      </body>
    </html>
  );
}
