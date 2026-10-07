import type { MetadataRoute } from 'next';

// Everything behind sign-in redirects to /login, so there is nothing to hide
// from crawlers; this only stops them getting a 404 for robots.txt.
export default function robots(): MetadataRoute.Robots {
  return { rules: [{ userAgent: '*', allow: '/' }] };
}
