# SHEIN Product Image Scraper

Local SHEIN product image scraper focused on fast, stable extraction of product titles and gallery image URLs.

It does not use browser automation and it does not use an external scraping provider. Instead, it reads SHEIN mobile web config, generates the same signed request headers used by SHEIN's mobile app, calls the product BFF endpoint, and extracts images from the returned JSON.

## Features

- Extracts `goods_id` from normal SHEIN product URLs
- Supports regional URLs such as `ch.shein.com`
- Uses SHEIN mobile BFF product data instead of rendered HTML
- Generates SHEIN request headers locally with Node.js
- Caches SHEIN public SDK files in `.shein_sdk_cache/`
- Returns ordered product gallery images
- Deduplicates duplicate image sizes/formats
- Supports plain text output, JSON output, and image download

## Requirements

Python packages:

```text
bs4
curl_cffi
requests
```

System dependency:

```text
node
```

`curl_cffi` is recommended because it gives the script a browser-like TLS profile. Plain `requests` is kept as a fallback, but it is less reliable against SHEIN.

## Setup

Create and activate a virtual environment:

```bash
python -m venv venv
source venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Check that Node.js is available:

```bash
node -v
```

## Usage

Basic usage:

```bash
python m.py "https://ch.shein.com/product-name-p-250104714.html?mallCode=1"
```

JSON output:

```bash
python m.py "https://ch.shein.com/product-name-p-250104714.html?mallCode=1" --json
```

Download images:

```bash
python m.py "https://ch.shein.com/product-name-p-250104714.html?mallCode=1" --download
```

Choose an output folder:

```bash
python m.py "https://ch.shein.com/product-name-p-250104714.html?mallCode=1" --download --out images
```

Debug mode:

```bash
python m.py "https://ch.shein.com/product-name-p-250104714.html?mallCode=1" --debug
```

## Example Output

```text
goods_id: 250104714
source: https://m.shein.com/bff-api/product/get_goods_detail_static_data_v2?...
title: 1-Pack Outdoor Parking Acrylic Convex Mirror...
product images found: 12
https://img.ltwebstatic.com/v4/j/spmp/...
https://img.ltwebstatic.com/v4/j/spmp/...
```

JSON output looks like:

```json
{
  "goods_id": "250104714",
  "source": "https://m.shein.com/bff-api/product/get_goods_detail_static_data_v2?...",
  "title": "Product title",
  "image_count": 12,
  "images": [
    "https://img.ltwebstatic.com/..."
  ]
}
```

## How It Works

Short version:

1. Extract the SHEIN `goods_id` from the product URL.
2. Convert the URL to the mobile SHEIN form.
3. Fetch the mobile shell page or risk page.
4. Read SHEIN runtime config from that page.
5. Download/cache SHEIN public SDK JavaScript files.
6. Use Node.js to generate signed headers locally.
7. Call `https://m.shein.com/bff-api/product/get_goods_detail_static_data_v2`.
8. Extract ordered images from `info.productInfo`.

For the full technical explanation, read [HOW_IT_WORKS.md](HOW_IT_WORKS.md).

## Files

```text
m.py              main scraper script
requirements.txt Python dependencies
HOW_IT_WORKS.md  detailed processing explanation
.shein_sdk_cache cached SHEIN SDK files generated at runtime
```

## Troubleshooting

If you see:

```text
could not generate SHEIN signed headers
```

Check that Node.js is installed and available with:

```bash
node -v
```

If you see:

```text
SHEIN risk challenge 903
SHEIN risk challenge 909
```

SHEIN returned a risk challenge for the local HTTP client. The script reports this directly instead of silently returning zero images.

If no images are found, rerun with:

```bash
python m.py "SHEIN_PRODUCT_URL" --debug
```

The debug output shows which shell page was fetched, whether SDKs were cached/downloaded, which BFF URL was called, and whether SHEIN returned a challenge.

## Notes

This script depends on SHEIN's current mobile web internals. If SHEIN changes the BFF endpoint, required headers, SDK URLs, or JSON structure, the scraper may need updates.

Use responsibly and make sure your use case complies with applicable laws, site terms, and rate limits.
# shein_scrapper
