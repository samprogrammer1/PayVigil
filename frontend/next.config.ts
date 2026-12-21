import fs from "node:fs";
import path from "node:path";
import type { NextConfig } from "next";

function readRootAppName(): string | undefined {
  try {
    const rootEnv = path.resolve(__dirname, "..", ".env");
    if (!fs.existsSync(rootEnv)) return undefined;
    const lines = fs.readFileSync(rootEnv, "utf8").split(/\r?\n/);
    let appName: string | undefined;
    for (const raw of lines) {
      const line = raw.trim();
      if (!line || line.startsWith("#")) continue;
      if (line.startsWith("NEXT_PUBLIC_APP_NAME=")) {
        const val = line.slice("NEXT_PUBLIC_APP_NAME=".length).trim().replace(/^["']|["']$/g, "");
        if (val) return val;
      }
      if (line.startsWith("APP_NAME=")) {
        const val = line.slice("APP_NAME=".length).trim().replace(/^["']|["']$/g, "");
        if (val) appName = val;
      }
    }
    return appName;
  } catch {
    return undefined;
  }
}

const nextConfig: NextConfig = {
  output: "standalone",
  env: {
    NEXT_PUBLIC_APP_NAME:
      process.env.NEXT_PUBLIC_APP_NAME ||
      process.env.APP_NAME ||
      readRootAppName() ||
      "PayMind AI",
  },
};

export default nextConfig;
