import { config } from "dotenv";
import { drizzle } from "drizzle-orm/node-postgres";
import { Pool } from "pg";
import { schema } from "./schema";

config({ path: ".env" }); // or .env.local

const caCert = process.env.DATABASE_CA;

const pool = new Pool({
  connectionString: process.env.DATABASE_URL as string,
  ssl: caCert
    ? { ca: caCert, rejectUnauthorized: true }
    : { rejectUnauthorized: false },
});

export const db = drizzle(pool, { schema });
