/**
 * DESKTOP=1 builds a static export for the Windows desktop app (electron/). The /api/ai route handler (route.ts)
 * is moved aside during that build by scripts/build-desktop.mjs; the desktop shell serves /api/ai itself.
 * @type {import('next').NextConfig}
 */
const desktop = process.env.DESKTOP === "1";
const nextConfig = desktop
  ? { reactStrictMode: true, output: "export", trailingSlash: true, images: { unoptimized: true } }
  : { reactStrictMode: true };
export default nextConfig;
