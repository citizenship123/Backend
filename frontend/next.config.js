/** @type {import('next').NextConfig} */
const nextConfig = {
  output: 'standalone',
  // Keep the existing Vercel domain while the API runs on the Oracle VM.
  // The rewrite is server-side, so browser requests stay same-origin HTTPS.
  async rewrites() {
    return [
      {
        source: '/api/:path*',
        destination: 'http://141.147.187.76/api/:path*',
      },
    ];
  },
}

module.exports = nextConfig
