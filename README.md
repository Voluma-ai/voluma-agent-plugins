# Voluma for AI assistants

Connect your AI assistant to [Voluma](https://voluma.ai), so it can read your 3D scenes, work in the scene you have open in Voluma Studio, and run ready-made workflows on your scans.

This repository is a plugin marketplace with one plugin, `voluma`. It adds:

- **The Voluma connector** (MCP server at `https://api.voluma.ai/mcp`). Your assistant can list and read your scenes, show you where a setting is in Studio, change the scene you have open, and upload files to a project.
- **Skills**, step-by-step workflows the assistant follows:
  - **scenes** keeps the assistant on the connector for everything in your account, and tells you how to connect when it is not signed in yet.
  - **scan-to-ifc-report** turns a scan into an IFC model, a presentation and a report (see [Scan to IFC report](#scan-to-ifc-report)).

## What the assistant can and cannot do

- It only sees the scenes of the organizations you belong to, with the permissions you have.
- Changes to a scene land in your open Studio tab as **unsaved changes**. Nothing is saved until you review it and click Save; Revert throws it away.
- Uploads are the exception. Studio asks you to allow **each file** before it is uploaded, and an uploaded file is kept at once: Revert does not remove it. You can delete it on the project's Files tab.
- You can disconnect the assistant at any time under **Account › AI assistants** in Voluma.

## Install

You need a Voluma account. You sign in to Voluma and allow the connection the first time the assistant uses it; no token is needed.

### Claude Code

```text
/plugin marketplace add Voluma-ai/voluma-agent-plugins
/plugin install voluma@voluma
```

Then run `/mcp`, choose `plugin:voluma:voluma` and sign in.

### Updating

Apps do not always fetch a marketplace you added yourself again, so a new version may not show up. Refresh it and update:

```text
/plugin marketplace update voluma
/plugin update voluma@voluma
```

In a terminal the same commands are `claude plugin marketplace update voluma` and `claude plugin update voluma@voluma`; they also update the Claude app. Then quit the app completely (on Linux it keeps running in the system tray when you close its window) and start it again.

### Claude app (Cowork)

1. Open **Settings › Plugins** (in some versions **Customize › Plugins**), choose **Browse plugins**, add a marketplace and enter `Voluma-ai/voluma-agent-plugins`.
2. Install the **Voluma** plugin.
3. Under **Connectors**, click **Connect** next to voluma. Sign in and click **Allow** on the Voluma consent page.

Plugins are saved to your account, so the plugin also works in chat and in the app's Code tab.

Skills that download or upload files (such as Scan to IFC report) run commands in Claude's sandbox, which only reaches the websites you allow:

- Individual plans: **Settings › Capabilities**, turn on **Use the internet while making files**, then under **Allowed websites** add `assets.voluma.ai` and `de1028f560703af57f221aeee8a0ba4b.r2.cloudflarestorage.com` (where uploads go).
- Team and Enterprise: an admin adds the same two domains under **Organization settings › Capabilities › Additional allowed domains**.

### Codex

In the Codex app:

1. Open **Plugins**, choose **Add a marketplace** and enter `Voluma-ai/voluma-agent-plugins`.
2. Install the **Voluma** plugin.
3. Open **Settings › MCP servers**, find **voluma** under *From plugins* and click **Authenticate**. Your browser opens: sign in to Voluma and click **Allow**. The browser then shows a local page saying "Authentication complete"; close it.
4. Start a new task.

Codex does not ask you to sign in on its own: do step 3 before your first question. If you skip it, the assistant may open a voluma.ai login page in its own browser instead; close that and do step 3.

With the Codex CLI:

```bash
codex plugin marketplace add Voluma-ai/voluma-agent-plugins
codex plugin add voluma@voluma
codex mcp login voluma
```

The last command opens your browser to sign in to Voluma. The app and the CLI share their settings, so signing in with one also signs in the other.

### Antigravity

```bash
agy plugin install https://github.com/Voluma-ai/voluma-agent-plugins
```

The plugin is shared by the Antigravity CLI, IDE and app. Antigravity asks you to sign in to Voluma the first time it uses the connector.

### Other apps

Any app that supports MCP servers, ChatGPT included, can connect to `https://api.voluma.ai/mcp` directly, without the skills. The [Voluma docs](https://docs.voluma.ai/en/api/connect-assistant) have the steps for each app.

## Scan to IFC report

Turns a Voluma scene with an LCC2 scan into:

- **An IFC model** (IFC4) with storeys, rooms and their areas, walls, roof, doors and windows.
- **A presentation in your scene**: a first-person walk, a 3D floorplan with the IFC model, one cutaway view per storey with room measurements, and thumbnails. It arrives as unsaved changes for you to review.
- **A report** (A4 PDF) with plans, dollhouse cutaways, room areas, floor finishes and a checklist for a site visit.

Ask for it in your own words, for example: *"Turn my scene Garden house into an IFC model and a report."*

What it needs:

- A scene whose scan has a collision mesh (LCC2 scans from XGRIDS do).
- The scene open in Voluma Studio while the assistant works: that is where the presentation appears and where you allow the uploads (the IFC file and one thumbnail per view).
- Python 3. The assistant installs the Python packages it needs into a separate environment in its working folder, not into your system.

The assistant measures from the scan, so check the result: it tells you how confident it is about each room, which floor finishes it could not see, and what to check on site.

## Troubleshooting

| Problem | What to do |
|---|---|
| The assistant cannot find your scenes or your open Studio tab | The connector is signed in to another Voluma account (the browser was signed in as someone else). Disconnect the connector, connect again and check the account on the Voluma consent page; use **Use another account** if it is wrong. |
| The assistant asks you to log in to voluma.ai in a browser | The connector is not signed in. Close that page and connect the connector instead (see [Install](#install) for your app), then start a new conversation. |
| Voluma tools show up twice | You also added the Voluma server by hand (a custom connector, or `claude mcp add ...`). Remove that one. |
| Downloads from `assets.voluma.ai` fail with 403 | The sandbox does not allow that website. Add it as described under [Claude app (Cowork)](#claude-app-cowork). |
| The upload request gets no answer | Keep the scene open in a visible Studio tab. If Studio has been open for a long time, reload the tab and ask again. |
| An upload cannot be sent | The upload address is not allowed in the sandbox. Allow it, or drop the files on the project's Files tab yourself when the assistant asks. |

## Development

```bash
claude plugin validate .
claude --plugin-dir .
```

The second command loads the plugin from this folder for one Claude Code session, without installing it.

Each app reads its own manifest and server config; all of them share `skills/`:

| App | Manifest | Server config |
|---|---|---|
| Claude | `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` | `.mcp.json` |
| Codex and ChatGPT | `plugin.json` (Codex also reads the Claude marketplace file) | `mcp.json` |
| Antigravity | `.antigravity-plugin/plugin.json` | `mcp_config.json` |

Keep the name, version and description the same in all three manifests. Raise the version for every change people should get: apps only offer an update when the version number changes. `agy plugin validate --strict .` checks the Antigravity files; it warns about the files of the other apps, which is expected.

## Licence

[Apache License 2.0](LICENSE). The licence covers the code and skills in this repository. It does not cover the Voluma service or the Voluma name and logo.
