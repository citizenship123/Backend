import type { Metadata } from "next";
import { headers } from "next/headers";
import "@fontsource-variable/inter/wght.css";
import "./globals.css";
import { ThemeScript } from "@/components/theme-script";
import { I18nProvider } from "@/components/i18n-provider";

export const metadata: Metadata = {
  title: "Ilm AI — Student & Research Community",
  description: "Find study groups, connect with project collaborators, share research and course materials, and learn together with Ilm AI.",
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
