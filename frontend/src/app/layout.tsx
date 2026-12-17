import type { Metadata } from "next";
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

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <ThemeScript />
      </head>
      <body
        className="font-sans min-h-screen bg-background text-foreground antialiased"
      >
        <I18nProvider>{children}</I18nProvider>
      </body>
    </html>
  );
}
