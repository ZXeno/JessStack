---
name: visualize-pr
description: Add small visuals (trees, diffs, Mermaid diagrams) to pull request descriptions and comments on Azure DevOps, GitHub, GitLab, Gitea, or Forgejo, in a format the platform renders. The JessStack glossary in CLAUDE.md defines the source control and the tracker.
---

# Visualize PR

Help the reviewer understand the change visually. Use the smallest view that makes the key point clear.

## Rules

- Write one or two visuals for each pull request. Add more only if each one shows a different point.
- Put one or two sentences of prose next to each visual. Do not write a preamble.
- Select the visual type from the content, then select the output format from the platform.
- Do not write an HTML file for a pull request. No platform in this skill renders HTML with scripts in a PR description. Use a table or a plain-text view.

## Step 1. Find the platform

Use the first source that names a platform:

1. The `source control` line of the JessStack glossary.
2. The `tracker` line of the JessStack glossary. Refer to "Platform from the tracker".
3. The remote URL, from `git remote get-url origin`. Refer to "Platform from the remote URL".
4. The platform that the user or the pipeline configuration names.

### Platform from the tracker

| Tracker | Platform |
|---|---|
| Azure DevOps, ADO, or Azure Boards | Azure DevOps |
| GitHub Issues | GitHub |
| GitLab | GitLab |
| Gitea or Forgejo | Gitea or Forgejo |

Other trackers, such as Skuld or Jira, do not name a platform.

### Platform from the remote URL

| Remote host | Platform |
|---|---|
| `dev.azure.com`, `*.visualstudio.com`, or a path that contains `/_git/` | Azure DevOps |
| `github.com` | GitHub |
| `gitlab.com` or a host that contains `gitlab` | GitLab |
| `codeberg.org` or a host that contains `gitea` or `forgejo` | Gitea or Forgejo |

### No platform found

If you cannot find the platform, use the Azure DevOps rules. Their output is readable on all platforms.

### Tools

To read or update the pull request, use an MCP server for the platform first, then its CLI (for example `gh`, `glab`, `tea`, or `az repos`). If a call returns 401, 403, or another "unauthorized" result, stop and tell the user. Do not try a different tool.

## Step 2. Select the visual type

| Content | Visual |
|---|---|
| Pseudocode, call tree, component tree, file tree | Plain-text code block |
| Component interaction, control flow, data flow | Sequence or graph diagram |
| A change to a structure that exists | `diff` block. Match the diff shape to the topic (file tree, call tree, state flow). |
| Code that is mostly new, or a target shape to copy | Full code block with a language tag |
| Comparison of options or states | Markdown table |

Plain-text blocks, `diff` blocks, code blocks, and tables render on all five platforms. Only diagrams need the platform rules in Step 3.

## Step 3. Write the diagram for the platform

### GitHub, GitLab, Gitea, Forgejo

Write a fenced block with the `mermaid` tag in the PR description or comment. These platforms render it as a diagram.

````
```mermaid
sequenceDiagram
    User->>UI: choose command
    UI->>Daemon: send expanded prompt
    Daemon-->>UI: stream result
```
````

Each platform bundles its own Mermaid version. Use only the syntax in "Safe Mermaid syntax".

### Azure DevOps

Azure DevOps PR descriptions and comments show a `mermaid` block as raw code. Do not put a `mermaid` fence in them. Use the first option that is possible.

1. **Rendered image.** Render the diagram to PNG: `node "<skill-dir>/scripts/render-png.mjs" -i diagram.mmd -o diagram.png --theme dark`. Set `--theme` to the value of the `preferred theme` line of the JessStack glossary: `light` or `dark`. If the line is missing or holds another value, pass `dark`. Pele in `vendor/pele/` at the plugin root draws the diagram with the theme from `themes/`, and an installed Chrome, Chromium, Edge, Brave, or Firefox turns it into a PNG. It needs Node 22 or later and no network access. If it reports that it found no browser, pass `--browser <path>` or use option 2. Upload the PNG as a PR attachment with the credentials the pipeline already has, and add `![short description](attachment-url)` to the description. If the upload returns 401, 403, or another "unauthorized" result, stop and report it to the user. Do not try a different route.
2. **Plain-text diagram.** Write the interaction as a text block. This always renders.

````
```text
User    -> UI      choose command
UI      -> Daemon  send expanded prompt
Daemon --> UI      stream result (async)
```
````

If the pull request already adds or changes a `.md` file or a wiki page, you can put a Mermaid diagram in that file. Azure DevOps renders Mermaid in wiki pages and, on recent versions, in Markdown file previews. In those files use `graph`, not `flowchart`, and do not use the `---->` long arrow. Do not add a file to the pull request only to hold a diagram unless the user asks.

## Safe Mermaid syntax

- Use `sequenceDiagram` or `graph TD` / `graph LR`.
- Do not use new diagram types, HTML tags in labels, or Font Awesome icons.
- Keep labels short and free of `#`, `;`, and unbalanced brackets.
- Keep each diagram below 15 participants or nodes. Split a larger diagram.

## Check before you post

- Each visual shows one point, and the prose names that point.
- On Azure DevOps, the description contains no `mermaid` fence.
- The description is readable as raw text, because API clients and email notifications show the source.
