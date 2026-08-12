# Configuring GlyphsIconGrid with Glyphs MCP

GlyphsIconGrid stores font/master configuration as `IconGrid.*` custom
parameters. Its optional fixed horizontal center is a separate layer policy at
`layer.userData["com.litsquare.icongrid"]`, independent from artwork and path
semantics. The local
[Glyphs MCP server](https://github.com/thierryc/Glyphs-mcp) exposes guarded
tools for both contracts. This repository includes the workflow skill at
[`skills/glyphs-mcp-icon-grid`](../skills/glyphs-mcp-icon-grid/SKILL.md).

Glyphs MCP changes the open document in memory and asks Glyphs to redraw. It does not save the font automatically.

## Connect to the intended Glyphs version

Glyphs 3 and Glyphs 4 may both be open, but their MCP plug-ins share local port `9680`. Only one server can own that port at a time.

1. In the intended version, choose **Edit → Glyphs MCP Server Status…** and start the server.
2. Select the MCP **Edit** tool profile. The read-only profile can inspect parameters but does not expose `set_custom_parameters`.
3. Configure the client for a direct Streamable HTTP connection to `http://127.0.0.1:9680/mcp/`.
4. Reload the MCP connection or start a new task after changing profiles so the client receives the updated tool list.
5. Call `get_server_info`, then `list_open_fonts`. Verify the Glyphs version and identify the target font by both `familyName` and `filePath`.

Do not assume `font_index: 0` when more than one document is open. Font indexes can also change as documents open or close.

## Install the Icon Grid skill

### From a release on macOS

Download and unzip the GlyphsIconGrid release, then double-click:

```text
Install GlyphsIconGrid Skill.command
```

Choose the shared location for Codex, Gemini, and Cursor; choose Claude for its separate personal skill location; or install both. This installer uses built-in macOS tools and the skill bundled in the release, so it needs neither a repository checkout nor Python. If a previous copy exists, it asks before replacement and moves the existing folder to a dated backup.

Restart the AI client, then invoke the installed skill as `$glyphs-mcp-icon-grid` when the client supports named skills.

### From a source checkout

The canonical source directory is `skills/glyphs-mcp-icon-grid/`. Keep it intact so `SKILL.md`, `agents/openai.yaml`, and `references/parameters.md` remain together.

Preview and install it with the repository helper:

```sh
python3 scripts/install_skill.py --client codex --scope user --dry-run
python3 scripts/install_skill.py --client codex --scope user
```

The supported user locations are:

| Client | Skill location | MCP configuration |
| --- | --- | --- |
| Codex Desktop/CLI | `~/.agents/skills/glyphs-mcp-icon-grid` | `~/.codex/config.toml` |
| Claude Code | `~/.claude/skills/glyphs-mcp-icon-grid` | `claude mcp add` |
| Gemini CLI | `~/.agents/skills/glyphs-mcp-icon-grid` | `~/.gemini/settings.json` |
| Cursor | `~/.agents/skills/glyphs-mcp-icon-grid` | `~/.cursor/mcp.json` |

For project scope, Codex, Gemini, and Cursor use `.agents/skills`; Claude Code uses `.claude/skills`. The double-click Mac installer installs only at user scope; use the source helper when project scope is required.

### MCP client examples

Codex `config.toml`:

```toml
[mcp_servers.glyphs-mcp]
url = "http://127.0.0.1:9680/mcp/"
```

Claude Code:

```sh
claude mcp add --scope user --transport http glyphs-mcp http://127.0.0.1:9680/mcp/
```

Gemini CLI `settings.json`:

```json
{
  "mcpServers": {
    "glyphs-mcp": {
      "httpUrl": "http://127.0.0.1:9680/mcp/"
    }
  }
}
```

Cursor `mcp.json`:

```json
{
  "mcpServers": {
    "glyphs-mcp": {
      "url": "http://127.0.0.1:9680/mcp/"
    }
  }
}
```

The [Glyphs MCP installer](https://github.com/thierryc/Glyphs-mcp) is the recommended way to install and start the server. The helper in this repository installs only the Icon Grid workflow skill and intentionally does not overwrite client MCP settings. Browser-only AI sessions normally cannot connect to a server bound to `127.0.0.1` on your Mac.

The skill enforces this sequence:

1. verify the server and target font;
2. resolve the exact master ID when master scope is involved;
3. review the configured and measured H stems for the target masters;
4. read font, master, or effective values, including inactive records;
5. validate requested values against the [parameter schema](../skills/glyphs-mcp-icon-grid/references/parameters.md);
6. preview the complete change set with `dry_run: true`;
7. re-identify the font before mutation;
8. apply the identical change set only with `dry_run: false` and `confirm: true`;
9. read the scope back and report `saved: false`.

The generic MCP calls below can also be used directly.

## Inspect or change fixed horizontal centering

Read the direct layer policy, its schema state, stored and resolved x, fallback
state, advance candidate, layer-content candidate, and concurrency fingerprint
with `get_icon_grid_horizontal_center`:

```json
{
  "font_index": 0,
  "glyph_name": "lightbulb",
  "layer_id": "LAYER-ID"
}
```

The layer-content candidate is the current union midpoint of paths and
components; the advance candidate is the current `layer.width / 2`. They are
suggestions only. Once Set stores an x, later artwork, role, selection, and
advance-width changes do not update it.

To enable the policy, copy the exact `stateFingerprint` returned by that read
into a dry-run call to `set_icon_grid_horizontal_center`:

```json
{
  "font_index": 0,
  "glyph_name": "lightbulb",
  "layer_id": "LAYER-ID",
  "center_x": 521.5,
  "expected_state_fingerprint": "FINGERPRINT",
  "dry_run": true,
  "confirm": false
}
```

Schema v1 accepts any finite absolute x coordinate. Apply the identical target,
coordinate, and fingerprint with `dry_run: false` and `confirm: true`, then read
again. A stale policy fingerprint is rejected. Artwork changes do not make the
fingerprint stale. The result reports previewed/applied data, native readback,
undo registration, redraw status, and `fontSaved: false`.

Reset follows the same preview/apply/readback sequence with
`reset_icon_grid_horizontal_center`:

```json
{
  "font_index": 0,
  "glyph_name": "lightbulb",
  "layer_id": "LAYER-ID",
  "expected_state_fingerprint": "FINGERPRINT",
  "dry_run": true,
  "confirm": false
}
```

Reset removes only `centerX`; it preserves artwork, path attributes, unrelated
layer namespaces, and unknown fields in a supported schema. Neither mutation
saves the font.

For “center the grid on the selected paths,” inspect the selected path entries,
ignore their roles, union their finite `bounds`, and calculate
`(minX + maxX) / 2`. Read the IconGrid state for a fresh fingerprint, preview
that explicit `center_x`, confirm the identical request, and read it back.
Path roles are never assigned or changed. For layer-content or advance
centering, pass the corresponding candidate returned by Get.

The Metadata Inspector's Paths view remains limited to semantic role metadata;
fixed IconGrid position is exposed through the reporter and dedicated tools.

## Inspect parameters safely

Start with server and document discovery:

```json
{}
```

Use that empty argument object first with `get_server_info` and then with `list_open_fonts`. For a master-level request, resolve IDs with `get_font_masters`:

```json
{
  "font_index": 0
}
```

Read all IconGrid records at font scope:

```json
{
  "font_index": 0,
  "scope": "font",
  "prefix": "IconGrid.",
  "include_inactive": true
}
```

Read records stored on one master:

```json
{
  "font_index": 0,
  "scope": "master",
  "master_id": "MASTER-ID",
  "prefix": "IconGrid.",
  "include_inactive": true
}
```

Read the values that are actually effective after master-over-font inheritance:

```json
{
  "font_index": 0,
  "scope": "effective",
  "master_id": "MASTER-ID",
  "prefix": "IconGrid."
}
```

Use these objects with `get_custom_parameters`. Reading `font`, `master`, and `effective` separately prevents an inherited value from being mistaken for a stored master override.

Review the native Glyphs stem metrics that supply the normal grid default:

```json
{
  "font_index": 0,
  "master_ids": ["REGULAR-MASTER-ID", "BOLD-MASTER-ID"],
  "reference_glyphs": ["H"],
  "include_measurements": true
}
```

Use this object with `review_master_stem_metrics`. Configured H-horizontal values are authoritative; outline measurements are suggestions when a stem is missing.

## Preview an intentional override

When a master needs a construction unit that intentionally differs from its H stem, preview an explicit `gridSize` with `set_custom_parameters`:

```json
{
  "font_index": 0,
  "scope": "master",
  "master_id": "REGULAR-MASTER-ID",
  "changes": {
    "IconGrid.gridSize": 96
  },
  "dry_run": true,
  "confirm": false
}
```

Inspect the returned create, update, delete, and no-op actions. Immediately call `list_open_fonts` again and confirm that the same index still identifies the same `familyName` and `filePath`.

To apply, repeat the complete call above with the identical target and `changes` object, changing only `dry_run` to `false` and `confirm` to `true`.

Then call `get_custom_parameters` again for the written scope. Report the read-back values and `saved: false`. The operation requests a redraw, but saving remains a separate user decision in Glyphs. Call a save tool only when the user explicitly asks to save.

When changing several masters, preview every batch first. Confirmed master writes happen sequentially and are not a single atomic transaction.

## Delete a value and restore inheritance

JSON `null` means delete the named custom-parameter record; it does not mean set the parameter's value to null.

Preview removal of a master override:

```json
{
  "font_index": 0,
  "scope": "master",
  "master_id": "MASTER-ID",
  "changes": {
    "IconGrid.gridSize": null
  },
  "dry_run": true,
  "confirm": false
}
```

After confirmed deletion, that master inherits `IconGrid.gridSize` from the font. If the font has no active valid record either, the plug-in uses the active master’s preferred H stem. It uses the built-in count-based defaults only when no usable stem exists. Deleting a font record does not remove a master override.

Use `null` only for an explicitly requested reset or deletion. A missing value is meaningful: do not write every default merely because no record exists.

## Guardrails and edge cases

- Never edit or patch a `.glyphs` file on disk while that document is open in Glyphs. Use Glyphs MCP for authorized changes, or close the document before editing the file directly.
- Preserve unrelated custom parameters and all glyph data.
- Keep shared font values and master exceptions in their separate scopes; do not copy resolved effective values into both.
- Stop if the MCP tool reports duplicate records for a targeted parameter. Resolve the ambiguity in Glyphs before retrying.
- Treat an inactive targeted record as a decision point. Editing its value may not enable it; either enable it manually or explicitly delete and recreate it.
- Validate every value before previewing. The accepted names, ranges, colors, booleans, and origins are listed in [Custom parameter reference](PARAMETERS.md).
- Prefer one batched `changes` object per scope so the preview accurately describes the intended operation.
- Never save or close unrelated open documents as part of parameter configuration.

## Example prompts

Use prompts that identify the target document, scope, and save policy:

- “Use `$glyphs-mcp-icon-grid` to inspect the effective IconGrid settings for the Regular master of `IconGrid-Test.glyphs`. Do not change or save anything.”
- “For this 1000-UPM icon set, review the Regular and Bold H stems and remove redundant `IconGrid.gridSize` overrides so the grid follows each master. Preview deletions first, read everything back, and do not save the font.”
- “Remove stored IconGrid values that merely repeat plug-in defaults, plus count settings ignored by a master `gridSize`. Preview every deletion and leave the document unsaved.”
- “Compare font, master, and effective `IconGrid.*` values for every master, including inactive records. Report duplicates or invalid values without fixing them.”
