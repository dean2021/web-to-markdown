---
name: web-to-markdown
description: Convert web pages to Markdown files with images. Uses Playwright headless browser with anti-detection measures (random User-Agents, realistic browser headers) to successfully render JavaScript-heavy pages and extract main content. Saves all images locally with relative paths.
---

# Web to Markdown

## Quick Start

Convert a URL to Markdown with images:

```bash
pip install -r scripts/requirements.txt
python scripts/scrape.py "https://example.com/article" -o ./output
```

## Features

- **Headless Browser Rendering**: Uses Playwright to render pages, handling JavaScript-heavy sites
- **Anti-Detection**: Random User-Agent rotation, realistic browser headers, stealth scripts
- **Content Extraction**: Uses readability-lxml to extract main article content only (removes navigation, ads, sidebars)
- **Image Downloading**: Downloads all images to local `images/` folder with relative Markdown references
- **Frontmatter**: Includes metadata (title, source URL, generation time)

## Usage Patterns

### Basic Conversion

Convert any URL to Markdown:

```bash
python scripts/scrape.py "https://example.com/page"
```

### Specify Output Directory

```bash
python scripts/scrape.py "https://example.com/page" -o ./my-articles
```

### Adjust Wait Time

For slow-loading pages (SPA, lazy-loaded content):

```bash
python scripts/scrape.py "https://example.com/page" -w 5
```

### Programmatic Usage

```python
from pathlib import Path
from scrape import save_markdown

# Save to current directory
md_path = save_markdown("https://example.com/article")

# Save to specific directory with custom wait time
md_path = save_markdown(
    url="https://example.com/article",
    output_dir="./articles",
    wait_time=5
)
```

## Output Structure

```
output-directory/
├── article-title.md          # Markdown file with frontmatter
└── images/
    ├── img_abc123def456.jpg
    └── img_987fed654abc.png
```

## Image Handling

- Images are downloaded during page rendering
- Original URL is preserved as `alt` text when available
- Relative paths in Markdown: `![alt text](images/img_hash.ext)`
- Supported formats: PNG, JPG, GIF, WebP, SVG, ICO

## Anti-Detection Features

- **Random User-Agent**: Rotates from a pool of realistic browser UAs
- **Stealth Script**: Removes `navigator.webdriver` flag
- **Realistic Headers**: Accept-Language, Accept-Encoding, etc.
- **Viewport**: 1920x1080 with locale/timezone settings

## Resources

### scripts/

- `scrape.py` - Main conversion script with Playwright
- `requirements.txt` - Python dependencies

### assets/ (deleted)

Not needed for this skill.
