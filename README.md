# Voluma agent plugins

Plugins for AI assistants. The one plugin so far, `voluma`, connects the Voluma MCP server and adds Voluma skills. The repository root is the plugin.

Status: first scaffold, Claude only. Not published anywhere yet.

## What is in it

| Path | What |
|---|---|
| `.claude-plugin/plugin.json` | Claude plugin manifest |
| `.claude-plugin/marketplace.json` | Lets Claude install the plugin straight from this repository |
| `.mcp.json` | The Voluma MCP server address. Users are expected to sign in with their Voluma account, no token (not yet tried through the plugin) |
| `skills/voluma-scan-to-ifc-report/` | Skill: an LCC2 scan scene becomes an IFC model, a Voluma presentation and a report |

The MCP server itself lives in the `voluma-supabase` repository (`supabase/functions/mcp`). This repository only points at it.

## Try it in Claude Code

Check the files:

```bash
claude plugin validate .
```

Load the plugin for one session without installing it:

```bash
claude --plugin-dir .
```

Once the repository is on GitHub as `Voluma-ai/voluma-agent-plugins`, people install it with:

```text
/plugin marketplace add Voluma-ai/voluma-agent-plugins
/plugin install voluma@voluma
```

Someone who already added a server named `voluma` by hand (`claude mcp add ... voluma ...`) sees the Voluma tools twice. Remove the hand-added one first.

## The scan to IFC skill

`SKILL.md` holds the steps. `scripts/` holds the tools it runs and `references/` the details it reads when needed.

| Script | Needs | Tested here |
|---|---|---|
| `fetch_mesh.py` | Python standard library | Run against a real scene: 32 tiles, about 5 MB |
| `common.py`, `build_ifc_from_spec.py`, `render_report_generic.py`, `thumbs.py`, `make_scene_patch.py` | `ifcopenshell trimesh pyvista shapely matplotlib pillow scipy` | Compile only. Copied from the original skill, where they ran in Claude's chat sandbox on three building types |

Two lines differ from the original scripts: the docstring of `make_scene_patch.py`, and `thumbs.py` now writes its temporary image to the system temp folder instead of `/tmp`.

## Open items

1. **Upload tool (built, not deployed).** `request_upload` asks the user in their open Studio tab to allow each file, then returns a signed address the skill PUTs the file to. It needs the voluma-supabase migration `20261127120000_studio_command_sign_upload.sql` and the `mcp` function deployed, and the voluma-studio change released. Until then the skill falls back to the user uploading in Studio. A mesh tool is not needed: the assets are public and `get_scene` already gives the index URL, so `fetch_mesh.py` covers it.
2. **Mesh access from the Claude app (chat and Cowork).** `fetch_mesh.py` works from a normal shell (Claude Code). The original skill got a 403 from `assets.voluma.ai` inside the Claude app's sandbox; the cause is most likely the sandbox's network rules, not Voluma's asset gateway, but that was not reproduced. Until a route is settled, step 1 probably stops in the app. MCP tools cannot fix this: a mesh is megabytes, and the server takes requests of at most 1 MB, so the bytes cannot pass through it. An upload tool hits the same wall, because the file still goes from the sandbox to Voluma's storage host. The route is the app letting the sandbox reach Voluma's hosts.
3. **Server address (done).** `.mcp.json` points at `https://api.voluma.ai/mcp`, the voluma-supabase `workers/api-gateway` in front of the `mcp` function. The address ends up in every install, so it never changes; the gateway keeps it stable if the function moves.
4. **Report step.** The tested route uses Claude's Docs connector (`references/report-claude-docs.md`). The fallback in `SKILL.md` is untested. A script that writes the PDF would make this step the same everywhere.
5. **ChatGPT and Gemini.** Not added yet. They read the same `skills/` folder and need their own manifest and MCP config beside the Claude ones (ChatGPT: `plugin.json` and `mcp.json` at the root; Antigravity CLI: `.antigravity-plugin/plugin.json` and `mcp_config.json`). Check each format against the vendor's current docs when adding it.
6. **Licence.** None chosen yet.
7. **End-to-end run.** The rewritten skill has not been run as a whole from this repository. Checked so far: `claude plugin validate` passes, and a Claude Code session started with `--plugin-dir .` lists the skill as `voluma:voluma-scan-to-ifc-report` and the `voluma` server.
8. **Example spec.** `references/spec-format.md` keeps the geometry of a real scanned house, with its address removed. Confirm that is fine before the first commit, or replace it with made-up numbers.
