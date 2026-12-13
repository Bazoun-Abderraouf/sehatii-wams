#!/usr/bin/env bash
# Builds rapport.pdf from rapport.md: pandoc (Markdown -> HTML), then Chromium (Playwright) prints the PDF.
set -eu
cd "$(dirname "$0")"
pandoc rapport.md -f markdown -t html5 --standalone --metadata pagetitle="Sehatii - rapport technique WAMS" \
  --css report.css --embed-resources -o rapport.html
node -e '
const { chromium } = require("playwright");
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage();
  await p.goto("file://" + process.cwd() + "/rapport.html", { waitUntil: "load" });
  await p.pdf({ path: "rapport.pdf", format: "A4", printBackground: true,
    displayHeaderFooter: true, headerTemplate: "<div></div>",
    footerTemplate: "<div style=\"font-size:8px;width:100%;text-align:center;color:#64748b\">Sehatii - rapport technique WAMS - <span class=\"pageNumber\"></span> / <span class=\"totalPages\"></span></div>",
    margin: { top: "16mm", bottom: "18mm", left: "15mm", right: "15mm" } });
  await b.close();
})();'
rm -f rapport.html
echo "rapport.pdf written"
