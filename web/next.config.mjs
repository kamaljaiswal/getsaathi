// Plain files, handed out by the Python app at /admin. There is no Node on the server.
export default {
  turbopack: { root: import.meta.dirname },
  output: "export", basePath: "/admin", trailingSlash: true, images: { unoptimized: true },
};
