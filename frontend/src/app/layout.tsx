import type { Metadata } from "next";
import "@fontsource-variable/inter/wght.css";
import "./globals.css";
import { ThemeScript } from "@/components/theme-script";
import { I18nProvider } from "@/components/i18n-provider";

export const metadata: Metadata = {
  title: "Ilm AI — Student & Research Community",
  description: "Find study groups, connect with project collaborators, share research and course materials, and learn together with Ilm AI.",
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
