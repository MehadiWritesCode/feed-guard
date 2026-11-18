// scripts/add-header.mjs
import fs from "node:fs";
import path from "node:path";

const YEAR = "2026";
const AUTHOR = "Md. Mehadi Hasan";

const HEADER = `/*
 * FeedGuard - An AI-powered Chrome extension that protects your mental health on Facebook.
 * Copyright (C) ${YEAR} ${AUTHOR}
 *
 * SPDX-License-Identifier: AGPL-3.0-only
 *
 * Licensed under the GNU AGPL-3.0-only, with additional terms under
 * Section 7 of the AGPL-3.0. See LICENSE and NOTICE for details.
 *
 * Original Author: ${AUTHOR}
 */
`;

// Kon folder scan korbe
const TARGET_DIRS = ["backend", "frontend", "extensions"];

// Kon extension-e header dibe
const EXTENSIONS = new Set([".ts", ".tsx", ".js", ".jsx", ".mjs", ".py"]);

// Eigulo skip korbe
const IGNORE_DIRS = new Set([
  "node_modules",
  ".next",
  "dist",
  "build",
  ".git",
  "out",
]);
const IGNORE_FILES = new Set(["next-env.d.ts"]);

const MARKER = "SPDX-License-Identifier";

let added = 0;
let skipped = 0;

function walk(dir) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);

    if (entry.isDirectory()) {
      if (!IGNORE_DIRS.has(entry.name)) walk(full);
      continue;
    }

    if (IGNORE_FILES.has(entry.name)) continue;
    if (entry.name.endsWith(".d.ts")) continue;
    if (!EXTENSIONS.has(path.extname(entry.name))) continue;

    processFile(full);
  }
}

function processFile(file) {
  const content = fs.readFileSync(file, "utf8");

  // Already header thakle skip
  if (content.includes(MARKER)) {
    skipped++;
    return;
  }

  let newContent;

  // "use client" / "use server" thakle seta shobar upore thakte hobe
  const directiveMatch = content.match(
    /^(\s*["']use (?:client|server)["'];?\s*\n)/,
  );

  if (directiveMatch) {
    const directive = directiveMatch[1];
    newContent =
      directive +
      HEADER +
      "\n" +
      content.slice(directive.length).replace(/^\n+/, "");
  } else if (content.startsWith("#!")) {
    // shebang line thakle seta prothome rakhbo
    const idx = content.indexOf("\n") + 1;
    newContent = content.slice(0, idx) + HEADER + "\n" + content.slice(idx);
  } else {
    newContent = HEADER + "\n" + content;
  }

  fs.writeFileSync(file, newContent, "utf8");
  added++;
  console.log("Added:", file);
}

for (const dir of TARGET_DIRS) {
  if (fs.existsSync(dir)) walk(dir);
}

console.log(
  `\nDone. Added: ${added}, Skipped (already had header): ${skipped}`,
);
