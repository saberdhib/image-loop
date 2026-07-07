/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  // Allow <img> from the backend media host without next/image optimization.
  images: { unoptimized: true },
};

module.exports = nextConfig;
