#!/usr/bin/env python3
"""
webpage_to_pdf.py — Convert a full scrollable webpage to PDF (no clipping).

Setup (run once):
    pip install playwright
    playwright install chromium

Usage:
    python webpage_to_pdf.py <url> [output.pdf] [options]

Examples:
    python webpage_to_pdf.py https://example.com
    python webpage_to_pdf.py https://example.com out.pdf
    python webpage_to_pdf.py https://example.com --width 1440 --wait 4
    python webpage_to_pdf.py https://example.com --paginate   # A4 pages instead of one long sheet
"""

import argparse
import asyncio
import sys
from pathlib import Path
from urllib.parse import urlparse

# ── Friendly import check ──────────────────────────────────────────────────────
try:
    from playwright.async_api import async_playwright  # noqa: F401
except ModuleNotFoundError:
    sys.exit(
        "\n❌  Playwright is not installed.\n"
        "   Run:  pip install playwright && playwright install chromium\n"
    )


# ── Helpers ───────────────────────────────────────────────────────────────────


def validated_url(url: str) -> str:
    parsed = urlparse(url)
    return url if parsed.scheme else "https://" + url


def output_name_from_url(url: str) -> str:
    parsed = urlparse(url)
    raw = (parsed.netloc + parsed.path).strip("/").replace("/", "_") or "page"
    safe = "".join(c if c.isalnum() or c in "-_." else "_" for c in raw)
    return safe[:80] + ".pdf"


# ── Core capture ──────────────────────────────────────────────────────────────


async def capture(
    url: str,
    output_path: str,
    viewport_width: int,
    wait_seconds: float,
    print_background: bool,
    paginate: bool,  # True → A4 pages, False → one continuous tall sheet
    margin: str,
    clean: bool = False,  # True → strip sidebars/navbars, keep only main content
) -> None:
    from playwright.async_api import async_playwright

    print(f"\n  🌐  URL      : {url}")
    print(f"  📄  Output   : {output_path}")
    use_paginate = paginate or clean
    mode_label = "Paginated A4" if use_paginate else "Full-page (single sheet)"
    print(f"  📐  Mode     : {mode_label}")
    if clean:
        print(f"  🧹  Clean    : stripping sidebars & navbars")

    import shutil

    system_chromium = (
        shutil.which("chromium")
        or shutil.which("chromium-browser")
        or shutil.which("google-chrome")
        or shutil.which("google-chrome-stable")
    )
    launch_kwargs = {}
    if system_chromium:
        launch_kwargs["executable_path"] = system_chromium

    async with async_playwright() as p:
        browser = await p.chromium.launch(**launch_kwargs)
        page = await browser.new_page(viewport={"width": viewport_width, "height": 900})

        # ── 1. Load page ──────────────────────────────────────────────────────
        print("  ⏳  Loading page …")
        await page.goto(url, wait_until="networkidle", timeout=60_000)

        if wait_seconds > 0:
            print(f"  ⏳  Extra wait {wait_seconds}s for JS/animations …")
            await asyncio.sleep(wait_seconds)

        # ── 2. Find the real scrollable container ─────────────────────────────
        #   Many SPAs (Next.js, etc.) scroll inside a <div> or <main>, not
        #   the document body.  We detect the deepest element whose
        #   scrollHeight significantly exceeds its clientHeight.
        scroll_selector = await page.evaluate("""
            () => {
                let best = null;
                let bestHeight = 0;
                for (const el of document.querySelectorAll('*')) {
                    if (el.scrollHeight > el.clientHeight + 100) {
                        const oy = getComputedStyle(el).overflowY;
                        if (oy === 'auto' || oy === 'scroll' || oy === 'overlay') {
                            if (el.scrollHeight > bestHeight) {
                                bestHeight = el.scrollHeight;
                                best = el;
                            }
                        }
                    }
                }
                if (best) {
                    // Tag it so we can find it again
                    best.setAttribute('data-pdf-scroll-target', '1');
                    return '[data-pdf-scroll-target]';
                }
                return null;   // fall back to window scroll
            }
        """)

        use_container = scroll_selector is not None
        if use_container:
            print(f"  🔍  Detected inner scroll container — scrolling it directly")
        else:
            print(f"  🔍  Using document-level scroll")

        # ── 3. Scroll to trigger lazy-loaded content ──────────────────────────
        print("  🖱️   Scrolling to reveal all lazy content …")
        if use_container:
            await page.evaluate(
                """
                (sel) => new Promise(resolve => {
                    const el = document.querySelector(sel);
                    let scrolled = 0;
                    const MAX   = 300_000;
                    const STEP  = 400;
                    const DELAY = 100;
                    const id = setInterval(() => {
                        el.scrollBy(0, STEP);
                        scrolled += STEP;
                        if (scrolled >= el.scrollHeight || scrolled >= MAX) {
                            clearInterval(id);
                            el.scrollTo(0, 0);
                            resolve();
                        }
                    }, DELAY);
                })
            """,
                scroll_selector,
            )
        else:
            await page.evaluate("""
                () => new Promise(resolve => {
                    let scrolled = 0;
                    const MAX   = 300_000;
                    const STEP  = 400;
                    const DELAY = 100;
                    const id = setInterval(() => {
                        window.scrollBy(0, STEP);
                        scrolled += STEP;
                        if (scrolled >= document.body.scrollHeight || scrolled >= MAX) {
                            clearInterval(id);
                            window.scrollTo(0, 0);
                            resolve();
                        }
                    }, DELAY);
                })
            """)
        await asyncio.sleep(1.0)

        # ── 3b. Quick second pass — catches late-loading lazy content ─────────
        if use_container:
            await page.evaluate(
                """
                (sel) => new Promise(resolve => {
                    const el = document.querySelector(sel);
                    let scrolled = 0;
                    const STEP  = 800;
                    const DELAY = 60;
                    const id = setInterval(() => {
                        el.scrollBy(0, STEP);
                        scrolled += STEP;
                        if (scrolled >= el.scrollHeight) {
                            clearInterval(id);
                            el.scrollTo(0, 0);
                            resolve();
                        }
                    }, DELAY);
                })
            """,
                scroll_selector,
            )
        else:
            await page.evaluate("""
                () => new Promise(resolve => {
                    let scrolled = 0;
                    const STEP  = 800;
                    const DELAY = 60;
                    const id = setInterval(() => {
                        window.scrollBy(0, STEP);
                        scrolled += STEP;
                        if (scrolled >= document.body.scrollHeight) {
                            clearInterval(id);
                            window.scrollTo(0, 0);
                            resolve();
                        }
                    }, DELAY);
                })
            """)
        await asyncio.sleep(0.8)

        # ── 4. Measure FULL document height ──────────────────────────────────
        #   If the page uses an inner scroll container, we need to "unwrap" it
        #   so the content flows naturally for the PDF renderer.  We do this by
        #   removing overflow constraints, fixed heights, and flex clipping on
        #   the container and ALL its ancestors, then force-expand to the real
        #   content height.
        full_height = await page.evaluate("""
            () => {
                const target = document.querySelector('[data-pdf-scroll-target]');
                if (target) {
                    const realHeight = target.scrollHeight;

                    // Walk from scrollable element up to <html>, blowing open
                    // every ancestor so content can flow to its natural height.
                    let el = target;
                    while (el) {
                        el.style.setProperty('overflow',   'visible', 'important');
                        el.style.setProperty('overflow-y', 'visible', 'important');
                        el.style.setProperty('max-height', 'none',    'important');
                        el.style.setProperty('height',     'auto',    'important');
                        el.style.setProperty('min-height', '0',       'important');
                        el.style.setProperty('flex-shrink','0',       'important');
                        el.style.setProperty('flex-basis', 'auto',    'important');
                        el = el.parentElement;
                    }
                    document.documentElement.style.setProperty('height', 'auto', 'important');
                    document.documentElement.style.setProperty('overflow', 'visible', 'important');
                    document.body.style.setProperty('height', 'auto', 'important');
                    document.body.style.setProperty('overflow', 'visible', 'important');

                    // Force the target to its full content height
                    target.style.setProperty('height', realHeight + 'px', 'important');

                    // Return the larger of the container content or the document
                    return Math.max(
                        realHeight,
                        document.body.scrollHeight,
                        document.documentElement.scrollHeight
                    );
                }
                return Math.max(
                    document.body.scrollHeight,
                    document.documentElement.scrollHeight,
                    document.body.offsetHeight,
                    document.documentElement.offsetHeight
                );
            }
        """)
        print(f"  📏  Page dimensions: {viewport_width}px × {full_height}px")

        # ── 5. Clean mode — strip sidebars, navbars, fixed UI chrome ─────
        if clean:
            print("  🧹  Removing sidebars, headers, and fixed overlays …")
            # Nuclear option: extract the content from the scroll container
            # and replace the entire <body> with a simple flowing layout.
            # SPA flex/fixed layouts are hostile to print — this bypasses them.
            await page.evaluate("""
                () => {
                    const target = document.querySelector('[data-pdf-scroll-target]');
                    if (!target) return;

                    // Grab all stylesheets so theming/fonts still work
                    const styles = document.querySelectorAll('style, link[rel=\"stylesheet\"]');

                    // Extract content HTML
                    const contentHTML = target.innerHTML;

                    // Replace the entire body
                    document.body.innerHTML = '';
                    document.body.style.cssText = 'margin:0; padding:24px; overflow:visible !important; height:auto !important; position:static !important;';
                    document.documentElement.style.cssText = 'overflow:visible !important; height:auto !important;';

                    // Create a simple wrapper
                    const wrapper = document.createElement('div');
                    wrapper.style.cssText = 'max-width:100%; width:100%; margin:0 auto; overflow:visible;';
                    wrapper.innerHTML = contentHTML;

                    // Expand any max-width constraints on descendant elements
                    for (const child of wrapper.querySelectorAll('*')) {
                        const cs = getComputedStyle(child);
                        if (cs.maxWidth !== 'none' && cs.maxWidth !== '100%') {
                            child.style.setProperty('max-width', '100%', 'important');
                        }
                        // Remove any fixed/absolute positioning within content
                        const pos = cs.position;
                        if (pos === 'fixed' || pos === 'absolute') {
                            child.style.setProperty('position', 'static', 'important');
                        }
                    }

                    document.body.appendChild(wrapper);
                }
            """)

        # ── 5b. Force background colours to print ─────────────────────────────
        await page.add_style_tag(
            content="""
            * {
                -webkit-print-color-adjust: exact !important;
                color-adjust: exact !important;
                print-color-adjust: exact !important;
            }
        """
        )

        # ── 5c. Inject @media print overrides to ensure content flows ─────────
        #   SPAs often use fixed/flex viewport layouts that collapse in print.
        #   This forces everything to display as a natural flowing block.
        await page.add_style_tag(
            content="""
            @media print {
                html, body {
                    height: auto !important;
                    overflow: visible !important;
                    position: static !important;
                }
                [data-pdf-scroll-target],
                [data-pdf-scroll-target] * {
                    overflow: visible !important;
                    max-height: none !important;
                }
            }
            /* Also outside @media print — Chromium uses screen styles for pdf */
            html, body, html > *, body > * {
                position: static !important;
            }
        """
        )

        # ── 5d. Set viewport tall enough so content can expand ────────────────
        await page.set_viewport_size(
            {"width": viewport_width, "height": full_height + 100}
        )
        await asyncio.sleep(0.5)

        # ── 5e. Re-measure after all DOM modifications ────────────────────────
        final_height = await page.evaluate("""
            Math.max(
                document.body.scrollHeight,
                document.documentElement.scrollHeight,
                document.body.offsetHeight,
                document.documentElement.offsetHeight
            )
        """)
        if final_height > full_height:
            full_height = final_height
            print(f"  📏  Adjusted height: {viewport_width}px × {full_height}px")

        # ── 6. Generate PDF ───────────────────────────────────────────────────
        # In clean mode, default to paginated A4 with margins for easy printing
        use_paginate = paginate or clean
        pdf_margin = margin if margin != "0mm" else ("10mm" if clean else "0mm")

        if use_paginate:
            # A4 pages — full content flows across multiple pages
            await page.pdf(
                path=output_path,
                format="A4",
                print_background=print_background,
                margin={
                    "top": pdf_margin,
                    "bottom": pdf_margin,
                    "left": pdf_margin,
                    "right": pdf_margin,
                },
                prefer_css_page_size=False,
            )
        else:
            # One continuous sheet sized to the FULL page height — no clipping
            await page.pdf(
                path=output_path,
                width=f"{viewport_width}px",
                height=f"{full_height + 20}px",  # +20 px safety buffer
                print_background=print_background,
                margin={"top": "0px", "bottom": "0px", "left": "0px", "right": "0px"},
            )

        await browser.close()

    size_kb = Path(output_path).stat().st_size // 1024
    print(f"\n  ✅  Saved → {output_path}  ({size_kb} KB)\n")


# ── CLI ───────────────────────────────────────────────────────────────────────


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Save a full scrollable webpage to PDF (no clipping).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("url", help="Webpage URL to capture")
    parser.add_argument(
        "output",
        nargs="?",
        default=None,
        help="Output PDF path (default: auto-named from URL)",
    )
    parser.add_argument(
        "--width",
        type=int,
        default=1280,
        metavar="PX",
        help="Viewport width in pixels (default: 1280)",
    )
    parser.add_argument(
        "--wait",
        type=float,
        default=2.0,
        metavar="SEC",
        help="Extra seconds to wait after page loads (default: 2)",
    )
    parser.add_argument(
        "--no-background",
        dest="background",
        action="store_false",
        default=True,
        help="Skip background colours/images",
    )
    parser.add_argument(
        "--paginate",
        action="store_true",
        default=False,
        help="Break into A4 pages instead of one continuous sheet",
    )
    parser.add_argument(
        "--margin",
        default="0mm",
        metavar="SIZE",
        help="Page margin for paginated mode, e.g. 10mm (default: 0mm)",
    )
    parser.add_argument(
        "--clean",
        action="store_true",
        default=False,
        help="Remove sidebars, navbars, and fixed overlays — content only",
    )

    args = parser.parse_args()

    url = validated_url(args.url)
    output = args.output or output_name_from_url(url)
    if not output.endswith(".pdf"):
        output += ".pdf"

    try:
        asyncio.run(
            capture(
                url=url,
                output_path=output,
                viewport_width=args.width,
                wait_seconds=args.wait,
                print_background=args.background,
                paginate=args.paginate,
                margin=args.margin,
                clean=args.clean,
            )
        )
    except KeyboardInterrupt:
        print("\nCancelled.")
        sys.exit(1)
    except Exception as exc:
        print(f"\n❌  Error: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
