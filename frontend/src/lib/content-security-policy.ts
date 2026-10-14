import { HOSTED_API_URL } from './hosted-api';

const GOOGLE_SIGN_IN = 'https://accounts.google.com/gsi/';

function origin(url: string | undefined): string | null {
  if (!url) return null;
  try {
    return new URL(url).origin;
  } catch {
    return null;
  }
}

/**
 * The page Content-Security-Policy for one response.
 *
 * Scripts must carry this response's nonce. 'strict-dynamic' then trusts the
 * scripts those load (Next.js chunks, Google Identity Services), so no host
 * allowlist is needed for scripts. Inline styles stay allowed: React style
 * props and KaTeX output depend on them, and styles cannot run code.
 */
export function buildContentSecurityPolicy(nonce: string, isDevelopment: boolean): string {
  const apiOrigins = new Set(
    [origin(process.env.NEXT_PUBLIC_API_URL), origin(HOSTED_API_URL)].filter(
      (value): value is string => Boolean(value)
    )
  );
  if (isDevelopment) {
    apiOrigins.add('http://localhost:*');
    apiOrigins.add('http://127.0.0.1:*');
    apiOrigins.add('ws://localhost:*'); // hot reload
  }

  const directives: Record<string, string[]> = {
    'default-src': ["'self'"],
    // React's development build evaluates code for debugging; production never does.
    'script-src': [
      "'self'",
      `'nonce-${nonce}'`,
      "'strict-dynamic'",
      ...(isDevelopment ? ["'unsafe-eval'"] : []),
    ],
    'style-src': ["'self'", "'unsafe-inline'", `${GOOGLE_SIGN_IN}style`],
    // Profile pictures are arbitrary https URLs; blob: and data: for previews.
    'img-src': ["'self'", 'data:', 'blob:', 'https:'],
    'font-src': ["'self'", 'data:'],
    'connect-src': ["'self'", ...apiOrigins, GOOGLE_SIGN_IN],
    'media-src': ["'self'", 'blob:'],
    'frame-src': [GOOGLE_SIGN_IN, 'blob:'],
    'worker-src': ["'self'", 'blob:'],
    // Documents open as blob: URLs in a new tab, which inherits this policy;
    // Chrome's PDF viewer counts as an object there. Only this app can mint blob: URLs.
    'object-src': ["'self'", 'blob:'],
    'base-uri': ["'self'"],
    'form-action': ["'self'"],
    'frame-ancestors': ["'self'"],
  };

  // No upgrade-insecure-requests: the nginx stack can be served over plain
  // HTTP, where upgrading same-origin requests would break every page.
  // HTTPS deployments get the same protection from Strict-Transport-Security.
  return Object.entries(directives)
    .map(([name, values]) => `${name} ${values.join(' ')}`)
    .join('; ');
}
