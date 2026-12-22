export default {
  output: "export",
  devIndicators: false,
  outputFileTracingRoot: process.cwd(),
  experimental: { cpus: 2 },
  webpack(config, { dev }) {
    if (!dev) config.cache = false;
    return config;
  },
};
