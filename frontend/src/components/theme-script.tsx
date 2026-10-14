export function ThemeScript({ nonce }: { nonce?: string }) {
  const code = `
    (() => {
      try {
        const stored = localStorage.getItem('ilm-ai-theme');
        const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
        const theme = stored || (prefersDark ? 'dark' : 'light');
        document.documentElement.classList.toggle('dark', theme === 'dark');
        document.documentElement.style.colorScheme = theme;
      } catch (_) {}
    })();
  `;

  return <script nonce={nonce} dangerouslySetInnerHTML={{ __html: code }} />;
}
