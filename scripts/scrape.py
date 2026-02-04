#!/usr/bin/env python3
"""
Web page to Markdown converter with image downloading.
Uses Playwright for headless browsing with anti-detection measures.
"""

import argparse
import os
import re
import sys
import hashlib
import mimetypes
from pathlib import Path
from urllib.parse import urljoin, urlparse
import random

from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup
from readability import Document


# Random User-Agent pool for anti-detection
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36 Edg/119.0.2151.72",
]


def get_random_ua() -> str:
    """Return a random user-agent from the pool."""
    return random.choice(USER_AGENTS)


def sanitize_filename(filename: str) -> str:
    """Sanitize filename for safe storage."""
    filename = re.sub(r'[<>:"/\\|?*]', '_', filename)
    filename = filename.strip('._ ')
    return filename[:100] if filename else 'unnamed'


def get_image_extension(content_type: str, url: str) -> str:
    """Determine file extension from content-type or URL."""
    ext = mimetypes.guess_extension(content_type)
    if ext:
        return ext

    parsed = urlparse(url)
    path = parsed.path.lower()

    if '.png' in path:
        return '.png'
    elif '.jpg' in path or '.jpeg' in path:
        return '.jpg'
    elif '.gif' in path:
        return '.gif'
    elif '.webp' in path:
        return '.webp'
    elif '.svg' in path:
        return '.svg'
    elif '.ico' in path:
        return '.ico'

    return '.bin'


def download_image_via_page(page, url: str, output_dir: Path, base_url: str) -> str:
    """Download an image using Playwright page and return the local path."""
    full_url = urljoin(base_url, url)

    try:
        # Use page.request with referer header for CDN protection bypass
        response = page.request.get(full_url, timeout=30000, headers={
            "Referer": base_url
        })

        if response.ok:
            content = response.body()
            content_type = response.headers.get("content-type", "")

            url_hash = hashlib.md5(full_url.encode()).hexdigest()[:12]
            ext = get_image_extension(content_type, full_url)
            filename = f"img_{url_hash}{ext}"
            filepath = output_dir / filename

            with open(filepath, 'wb') as f:
                f.write(content)

            return filename
    except Exception as e:
        print(f"Warning: Failed to download image {full_url}: {e}")

    return None


def extract_and_download_images(html: str, page, base_url: str, output_dir: Path) -> dict:
    """
    Find all images in HTML, download them, and update src paths.
    Returns dict mapping original URLs to local filenames.
    """
    soup = BeautifulSoup(html, 'html.parser')
    images_dir = output_dir / "images"
    images_dir.mkdir(exist_ok=True)

    local_image_map = {}

    for img in soup.find_all('img'):
        src = img.get('src') or img.get('data-src') or img.get('data-original')
        if not src:
            continue

        if src in local_image_map:
            local_path = local_image_map[src]
        else:
            local_path = download_image_via_page(page, src, images_dir, base_url)
            if local_path:
                local_image_map[src] = local_path

        if local_path:
            img['src'] = f"images/{local_path}"
            # Remove lazy-loading attributes
            for attr in ['data-src', 'data-original', 'data-lazy', 'data-srcset']:
                img.attrs.pop(attr, None)

    return str(soup)


def html_to_markdown(html: str) -> str:
    """Convert HTML to Markdown using simple rules."""
    soup = BeautifulSoup(html, 'html.parser')

    # Images - convert to markdown image syntax
    for img in soup.find_all('img'):
        src = img.get('src', '')
        alt = img.get('alt', '')
        if src and 'images/' in src:
            img.replace_with(f'![{alt}]({src})')

    # Headers
    for i in range(6, 0, -1):
        for tag in soup.find_all(f'h{i}'):
            text = tag.get_text(strip=True)
            prefix = '#' * i
            tag.replace_with(f'\n{prefix} {text}\n\n')

    # Bold and italic
    for tag in soup.find_all(['strong', 'b']):
        text = tag.get_text(strip=True)
        tag.replace_with(f'**{text}**')

    for tag in soup.find_all(['em', 'i']):
        text = tag.get_text(strip=True)
        tag.replace_with(f'*{text}*')

    # Links
    for a in soup.find_all('a'):
        href = a.get('href', '')
        text = a.get_text(strip=True)
        if href and text:
            a.replace_with(f'[{text}]({href})')

    # Code blocks
    for tag in soup.find_all(['code', 'pre']):
        if tag.find_parent('pre'):
            text = tag.get_text(strip=True)
            tag.replace_with(f'```\n{text}\n```\n')
        else:
            text = tag.get_text(strip=True)
            tag.replace_with(f'`{text}`')

    # Lists
    for tag in soup.find_all(['ul', 'ol']):
        items = []
        for li in tag.find_all('li', recursive=False):
            text = li.get_text(strip=True)
            prefix = '1. ' if tag.name == 'ol' else '- '
            items.append(f'{prefix}{text}')
        if items:
            tag.replace_with('\n' + '\n'.join(items) + '\n')

    # Blockquotes
    for tag in soup.find_all('blockquote'):
        text = tag.get_text(strip=True)
        lines = [f'> {line}' for line in text.split('\n') if line.strip()]
        tag.replace_with('\n' + '\n'.join(lines) + '\n')

    # Paragraphs
    for tag in soup.find_all('p'):
        text = tag.get_text(strip=True)
        tag.replace_with(f'\n{text}\n\n')

    # Divs and spans
    for tag in soup.find_all(['div', 'span']):
        text = tag.get_text()
        if text.strip():
            tag.replace_with(f'\n{text.strip()}\n')

    # Horizontal rules
    for tag in soup.find_all('hr'):
        tag.replace_with('\n---\n')

    # Line breaks
    for tag in soup.find_all('br'):
        tag.replace_with('\n')

    # Tables
    for table in soup.find_all('table'):
        rows = []
        for tr in table.find_all('tr'):
            cells = []
            for cell in tr.find_all(['td', 'th']):
                cells.append(cell.get_text(strip=True))
            rows.append('| ' + ' | '.join(cells) + ' |')
        if rows:
            table.replace_with('\n' + '\n'.join(rows) + '\n')

    text = soup.get_text()
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


def scrape_page(url: str, output_dir: str = ".", wait_time: int = 3) -> Path:
    """
    Main function to scrape a URL and save as Markdown.
    Downloads images while browser is still open.
    """
    output_path = Path(output_dir)
    output_path.mkdir(exist_ok=True)

    html_content = None
    title = "untitled"

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        context = browser.new_context(
            user_agent=get_random_ua(),
            viewport={"width": 1920, "height": 1080},
            locale="en-US",
            timezone_id="America/New_York",
            accept_downloads=True,
            ignore_https_errors=True,
        )

        context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {
                get: () => undefined
            });
        """)

        page = context.new_page()

        page.set_extra_http_headers({
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Sec-Fetch-User": "?1",
        })

        print(f"Loading: {url}")
        response = page.goto(url, wait_until="networkidle", timeout=60000)

        if wait_time > 0:
            page.wait_for_timeout(wait_time * 1000)

        title = page.title()
        full_html = page.content()

        # Use readability to extract main content
        print("Extracting main content...")
        doc = Document(full_html)
        main_html = doc.summary()
        extracted_title = doc.title() or title

        # Download images while browser is still open
        print("Downloading images...")
        updated_html = extract_and_download_images(main_html, page, url, output_path)

        browser.close()

    # Convert to Markdown
    print("Converting to Markdown...")
    markdown = html_to_markdown(updated_html)

    # Save markdown file
    safe_title = sanitize_filename(extracted_title)
    md_filename = f"{safe_title}.md"
    md_path = output_path / md_filename

    content = f"""---
title: "{extracted_title}"
source: "{url}"
generated: "{__import__('datetime').datetime.now().isoformat()}"
---

# {extracted_title}

{markdown}
"""

    with open(md_path, 'w', encoding='utf-8') as f:
        f.write(content)

    print(f"Saved to: {md_path}")

    images_dir = output_path / "images"
    if images_dir.exists():
        image_count = len(list(images_dir.glob('*')))
        print(f"Downloaded {image_count} images to: {images_dir}")

    return md_path


def main():
    parser = argparse.ArgumentParser(
        description="Convert web pages to Markdown with images"
    )
    parser.add_argument('url', help='URL to convert')
    parser.add_argument('-o', '--output', default='.', help='Output directory')
    parser.add_argument('-w', '--wait', type=int, default=3,
                        help='Seconds to wait after page load')

    args = parser.parse_args()

    try:
        scrape_page(args.url, args.output, args.wait)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
