// Bundles the dashboard strategy into the integration, which serves it to the frontend.
import { readFile } from "node:fs/promises";
import * as esbuild from "esbuild";

const manifest = JSON.parse(
  await readFile(
    new URL("../custom_components/philips_air_local/manifest.json", import.meta.url),
    "utf8",
  ),
);

/** @type {import("esbuild").BuildOptions} */
const options = {
  entryPoints: ["src/index.ts"],
  outfile: "../custom_components/philips_air_local/www/philips-air-local.js",
  bundle: true,
  format: "esm",
  target: "es2022",
  charset: "utf8",
  legalComments: "eof",
  define: { __VERSION__: JSON.stringify(manifest.version) },
  logLevel: "info",
};

if (process.argv.includes("--watch")) {
  const context = await esbuild.context({ ...options, sourcemap: "inline" });
  await context.watch();
} else {
  await esbuild.build({ ...options, minify: true });
}
