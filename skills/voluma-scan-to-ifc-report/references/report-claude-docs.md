# Report with Claude's Docs connector

Use this route only when the Docs connector tools are available (Claude). The sections and where the numbers come from are in step 6 of SKILL.md.

- Create the doc skeleton first (title, byline, pending blocks), open it, then fill one section per call.
- Images: artifact asset upload (max 10 per call), then a `batch` of blob creates (members `{"verb":"create","object":"blob","engine":"blob","payload":{"asset":"<opaque_id>"}}`), then `![alt](blob/<minted id>)` after the text.
- To rewrite a whole report: one update with an `insert` at root end of the new markdown plus a `delete` of all old top-level block ids with `ifRev`.
- Export PDF A4 with `pictures: fit`; the result is saved to a file: decode `data.bytes_b64`, check the pages with pdftoppm (contact sheet), then send the PDF to the user.
