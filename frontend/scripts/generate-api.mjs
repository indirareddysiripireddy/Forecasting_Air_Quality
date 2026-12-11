import { spawnSync } from "node:child_process";
import { resolve } from "node:path";
const python =
  process.env.AEROSENSE_PYTHON ??
  resolve(
    process.platform === "win32"
      ? "../.venv/Scripts/python.exe"
      : "../.venv/bin/python",
  );
const result = spawnSync(
  python,
  ["-X", "utf8", "../backend/scripts/export_openapi.py"],
  { stdio: "inherit" },
);
if (result.status !== 0) process.exit(result.status ?? 1);
const { default: openapiTS, astToString } = await import("openapi-typescript");
const { writeFile, readFile } = await import("node:fs/promises");
const { format } = await import("prettier");
const schema = await openapiTS(
  new URL("../src/lib/generated/openapi.json", import.meta.url),
);
await writeFile(
  new URL("../src/lib/generated/schema.d.ts", import.meta.url),
  await format(astToString(schema), { parser: "typescript" }),
);
const jsonPath = new URL("../src/lib/generated/openapi.json", import.meta.url);
await writeFile(
  jsonPath,
  await format(await readFile(jsonPath, "utf8"), { parser: "json" }),
);
console.log("Generated TypeScript contracts from FastAPI");
