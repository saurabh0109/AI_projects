# webpage-to-pdf

A command-line tool that converts any full-length webpage to a clean, paginated PDF — including pages built as single-page applications (SPAs) that scroll inside a container rather than the document body.

Key features:
- Automatically scrolls through the page to trigger lazy-loaded content
- Detects inner scroll containers (Next.js, React, etc.) and unwraps them
- `--clean` mode strips navbars, sidebars, and fixed overlays so the PDF contains only the main content
- Outputs a standard A4 PDF by default, or a single continuous sheet

---

## Requirements

- Python 3.11+
- [Playwright](https://playwright.dev/python/) (browser automation)
- A Chromium browser (system-installed **or** the one bundled with Playwright)

---

## Setup

### 1. Install Python dependencies

```bash
pip install -r requirements.txt
```

### 2. Install a browser

**Option A — use Playwright's bundled Chromium** (cross-platform, recommended if you have no system Chromium):

```bash
playwright install chromium
```

> On Linux you may also need system libraries. Run `playwright install-deps chromium` (requires sudo / apt).

**Option B — use your system Chromium** (works on NixOS / Replit without extra deps):

If `chromium` or `chromium-browser` is already on your `PATH`, the script detects and uses it automatically. No extra setup needed.

---

## Usage

```
python3 webpage_to_pdf.py <url> [output.pdf] [options]
```

### Arguments

| Argument | Description |
|---|---|
| `url` | The webpage URL to capture |
| `output` | Output filename (optional — defaults to a name derived from the URL) |

### Options

| Flag | Default | Description |
|---|---|---|
| `--clean` | off | Strip sidebars, navbars, and fixed UI overlays — content only |
| `--paginate` | off | Break output into A4 pages (automatically on when `--clean` is used) |
| `--width PX` | `1280` | Viewport width in pixels |
| `--wait SEC` | `2.0` | Extra seconds to wait after page load (useful for slow JS animations) |
| `--margin SIZE` | `0mm` | Page margin in paginated mode, e.g. `10mm` |
| `--no-background` | off | Skip background colours and images |

### Examples

```bash
# Basic capture — one continuous sheet, auto-named output
python3 webpage_to_pdf.py https://example.com

# Save to a specific file
python3 webpage_to_pdf.py https://example.com my-output.pdf

# Clean mode — strips chrome/nav, outputs A4 pages (great for docs/articles)
python3 webpage_to_pdf.py https://example.com --clean

# Wide viewport, extra wait time for heavy JS pages
python3 webpage_to_pdf.py https://example.com --width 1440 --wait 5

# Paginated A4 with margins, no background
python3 webpage_to_pdf.py https://example.com --paginate --margin 12mm --no-background
```

---

## How it works

1. Launches a headless Chromium browser
2. Navigates to the URL and waits for network activity to settle
3. Detects whether the page scrolls inside a custom container (common in SPAs) or the document body
4. Scrolls through the full page to trigger any lazy-loaded images or content
5. Removes CSS overflow and height constraints so the full content is visible to the PDF renderer
6. In `--clean` mode, replaces the entire `<body>` with just the main content, removing navbars, sidebars, and fixed overlays
7. Exports the page to PDF via Chromium's built-in PDF engine

---

## Output

- PDFs are saved in the current working directory
- Default filename is derived from the URL, e.g. `example.com_path_to_page.pdf`
- File size is printed on completion

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `playwright is not installed` | Run `pip install -r requirements.txt` |
| `error while loading shared libraries` | Run `playwright install chromium` or install system Chromium |
| Page loads but content is blank | Try increasing `--wait`, e.g. `--wait 5` |
| Content is cut off | Use `--clean` which forces a full-height reflowed layout |
| Background colours missing | Remove `--no-background` (it is off by default) |
