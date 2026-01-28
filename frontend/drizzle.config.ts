import { config } from "dotenv";
import { defineConfig } from "drizzle-kit";

config({ path: ".env" });

const caCert = process.env.DATABASE_CA;

export default defineConfig({
  schema: "./db/schema.ts",
  out: "./migrations",
  dialect: "postgresql",
  dbCredentials: {
    url: process.env.DATABASE_URL as string,
    ssl: caCert
      ? { ca: caCert, rejectUnauthorized: true }
      : { rejectUnauthorized: false },
  },
});
