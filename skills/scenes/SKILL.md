---
name: scenes
description: How to reach the user's Voluma account. Use for any request about their Voluma scenes, projects, files or Voluma Studio (list or find scenes, read or change a scene, upload a file), and whenever the Voluma tools are missing or ask to sign in.
---

# Working with Voluma scenes

Everything in the user's Voluma account goes through the Voluma connector, the MCP server this plugin adds as `voluma`. Its tools are `list_scenes`, `get_scene`, `get_scene_schema`, `list_recipes`, `get_recipe`, `find_docs`, and, while the user has the scene open in Voluma Studio, `get_studio_status`, `get_open_scene`, `find_setting`, `show_control`, `patch_scene` and `request_upload`. Follow the connector's own instructions for how to use them.

## Never go around the connector
- Do not open voluma.ai, Voluma Studio or the Voluma sign-in page in a browser tool to read, list or change the user's scenes, and do not ask the user to sign in there for you.
- Do not ask for the user's password or for a Voluma access token, and do not call Voluma's API with curl or a script.
- Looking at a scene's public view page to see the scan (for example to judge floor finishes) is fine; that reads no account data.

## When the Voluma tools are missing
If no Voluma tools are available, or a Voluma tool answers that authentication is needed, the connector is installed but not signed in. Stop and tell the user how to connect it in the app they are using:

| App | How to connect |
|---|---|
| Claude Code | Run `/mcp`, choose `plugin:voluma:voluma` and sign in. |
| Claude app (chat, Cowork, Code tab) | Settings › Connectors (in some versions Customize › Connectors), click **Connect** next to voluma. |
| Codex app | Settings › MCP servers, find **voluma** under *From plugins* and click **Authenticate**. |
| Codex CLI | Run `codex mcp login voluma`. |
| Antigravity | Run `/plugin`, choose voluma and choose **Sign in**. |

The user signs in to Voluma and clicks **Allow** on the Voluma consent page. Then they start a new conversation or task, since an app may only load the tools when a conversation starts, and ask again.

## When the tools work but a scene is missing
`list_scenes` only shows scenes of the organizations the signed-in account belongs to. If the user's scene is not there, the connector may be signed in to another Voluma account: show which organizations `list_scenes` returned and ask the user to disconnect the connector and connect again with the right account (the Voluma consent page shows the account and has **Use another account**).
