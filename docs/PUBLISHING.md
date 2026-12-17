# Publishing Checklist

The repository is ready to publish, but publishing requires account credentials that are not stored in the repo. Work through these steps in order.

## 1. PyPI (`temple-board`)

1. Create accounts/tokens on [pypi.org](https://pypi.org/) and [test.pypi.org](https://test.pypi.org/).
2. Build and check locally:
   ```bash
   python -m pip install --upgrade build twine
   python -m build
   python -m twine check dist/*
   ```
3. Upload to TestPyPI and verify install in a clean venv:
   ```bash
   python -m twine upload --repository testpypi dist/*
   pip install --index-url https://test.pypi.org/simple/ temple-board
   temple demo
   ```
4. Upload to PyPI:
   ```bash
   python -m twine upload dist/*
   ```
5. Update the README install section to lead with `pip install temple-board` / `uvx temple-board demo`, and cut a GitHub release if the package contents changed.

## 2. Official MCP Registry

1. Install the publisher CLI: `brew install mcp-publisher` (or download a release binary).
2. Authenticate with GitHub (`mcp-publisher login github`); the `name` in `server.json` must match a namespace you control (`io.github.rescue888/...`).
3. Update `server.json` if the version or description changes, then:
   ```bash
   mcp-publisher validate
   mcp-publisher publish
   ```
4. `server.json` points at the PyPI package (`temple-board`), so finish step 1 first.

## 3. Glama / PulseMCP / mcp.so listings

- [Glama](https://glama.ai/mcp/servers): sign in with GitHub, add the repository `rescue888/temple-protocol`. A Glama listing is also required by `punkpeye/awesome-mcp-servers`.
- [PulseMCP](https://www.pulsemcp.com/): submit the server via the site form.
- [mcp.so](https://mcp.so/): submit via the "Submit" form.

## 4. Awesome lists

Already opened PRs (see `docs/LAUNCH.md` for status):
- TensorBlock/awesome-mcp-servers
- Sagargupta16/awesome-mcp-servers
- AIAnytime/Awesome-MCP-Servers
- YuzeHao2023/Awesome-MCP-Servers
- mcpHQ/awesome-mcp-servers

Pending prerequisites:
- `punkpeye/awesome-mcp-servers`: needs a Glama listing first (step 3).
- `hesreallyhim/awesome-claude-code`: requires the repo to be at least 14 days old or have 100+ stars.
- `helloianneo/awesome-claude-code-skills`: requires >10 stars.

## 5. Community launch

Use the ready-to-post drafts in `docs/LAUNCH.md` (Show HN, Reddit, V2EX, 掘金). Post after the PyPI release so the first command in every post succeeds without `uv`.

## 6. Social preview

Upload a 1280×640 image (for example a screenshot of `docs/demo.svg` rendered in a browser) under **Settings → General → Social preview**.