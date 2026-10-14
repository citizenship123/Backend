/**
 * Security headers for every response. The Content-Security-Policy is set per
 * request in src/middleware.ts because it carries a fresh nonce.
 */
const securityHeaders = [
  { key: 'X-Content-Type-Options', value: 'nosniff' },
  { key: 'X-Frame-Options', value: 'SAMEORIGIN' },
  { key: 'Referrer-Policy', value: 'strict-origin-when-cross-origin' },
  // Microphone stays enabled for this origin: chat voice messages record audio.
  { key: 'Permissions-Policy', value: 'geolocation=(), microphone=(self), camera=()' },
  // Browsers ignore HSTS on plain HTTP, so this only takes effect behind TLS.
  // No includeSubDomains: other subdomains may still serve plain HTTP.
  ...(process.env.NODE_ENV === 'production'
    ? [{ key: 'Strict-Transport-Security', value: 'max-age=31536000' }]
    : []),
];

/** @type {import('next').NextConfig} */
const nextConfig = {
  output: 'standalone',
  poweredByHeader: false,
  async headers() {
    return [{ source: '/:path*', headers: securityHeaders }];
  },
};

module.exports = nextConfig;
