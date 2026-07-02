#!/usr/bin/env python3

import argparse
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from collections import OrderedDict
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlencode, urlparse, urlunparse

import requests
from bs4 import BeautifulSoup

try:
    from curl_cffi import requests as curl_requests
except Exception:
    curl_requests = None


USER_AGENT = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 "
    "Mobile/15E148 Safari/604.1"
)

HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.shein.com/",
}

XHR_HEADERS = {
    **HEADERS,
    "Accept": "application/json, text/plain, */*",
    "X-Requested-With": "XMLHttpRequest",
}

IMAGE_URL_RE = re.compile(
    r"(?:https?:)?//img\.(?:ltwebstatic|shein)\.com/[^\"'\s<>)\\]+",
    re.IGNORECASE,
)

BAD_CONTEXT_WORDS = {
    "paypal",
    "visa",
    "mastercard",
    "credit card",
    "apple pay",
    "google pay",
    "payment",
    "payments",
    "secure payment",
    "shopping security",
    "privacy",
    "security certificate",
    "logo",
    "icon",
    "sprite",
    "footer",
}

PRODUCT_JSON_HINTS = {
    "goods_img",
    "goodsimg",
    "goods_image",
    "goodsimage",
    "detail_image",
    "detailimage",
    "main_image",
    "mainimage",
    "productintrodata",
    "product_intro",
    "goods_img_list",
    "goodsimgs",
    "gallery",
    "thumbnail",
}

SCRIPT_DIR = Path(__file__).resolve().parent
SDK_CACHE_DIR = SCRIPT_DIR / ".shein_sdk_cache"

DEFAULT_ANTIIN_URL = (
    "https://sheinm.ltwebstatic.com/pwa_dist/libs/antiin/antiin.1.9.1.min.js"
)
DEFAULT_CSRANDOM_URL = (
    "https://sheinm.ltwebstatic.com/pwa_dist/libs/csrandom/csrandom.1.1.0.min.js"
)

SHEIN_SIGNER_JS = r"""
const crypto = require("crypto");

function setGlobal(name, value) {
  Object.defineProperty(globalThis, name, {
    value,
    writable: true,
    configurable: true,
  });
}

function setupBrowser(url, lang) {
  const store = new Map();
  const storage = {
    getItem: (key) => (store.has(key) ? store.get(key) : null),
    setItem: (key, value) => store.set(key, String(value)),
    removeItem: (key) => store.delete(key),
    clear: () => store.clear(),
  };
  const loc = new URL(url);

  function makeAnchor() {
    let current = new URL("about:blank");
    const anchor = {};
    Object.defineProperty(anchor, "href", {
      get() {
        return current.href;
      },
      set(value) {
        current = new URL(value, loc.href);
      },
      configurable: true,
    });
    for (const prop of [
      "protocol",
      "host",
      "hostname",
      "port",
      "pathname",
      "search",
      "hash",
      "origin",
    ]) {
      Object.defineProperty(anchor, prop, {
        get() {
          return current[prop] || "";
        },
        configurable: true,
      });
    }
    anchor.setAttribute = (name, value) => {
      if (name === "href") anchor.href = value;
      else anchor[name] = value;
    };
    anchor.getAttribute = (name) => anchor[name] || "";
    return anchor;
  }

  const document = {
    cookie: "",
    referrer: "",
    URL: loc.href,
    location: loc,
    addEventListener() {},
    removeEventListener() {},
    createElement(tag) {
      if (tag === "a") return makeAnchor();
      if (tag === "canvas") {
        return {
          getContext() {
            return {};
          },
          toDataURL() {
            return "";
          },
          style: {},
        };
      }
      return {
        style: {},
        setAttribute(name, value) {
          this[name] = value;
        },
        getAttribute(name) {
          return this[name] || "";
        },
        appendChild() {},
        removeChild() {},
      };
    },
    getElementById() {
      return null;
    },
    querySelector() {
      return null;
    },
    querySelectorAll() {
      return [];
    },
    documentElement: { clientWidth: 390, clientHeight: 844 },
    body: { appendChild() {}, removeChild() {}, style: {} },
  };

  const navigator = {
    userAgent:
      "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) " +
      "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 " +
      "Mobile/15E148 Safari/604.1",
    language: `${lang || "en"}-CH`,
    languages: [`${lang || "en"}-CH`, lang || "en", "en-US", "en"],
    platform: "iPhone",
    vendor: "Apple Computer, Inc.",
    hardwareConcurrency: 4,
    maxTouchPoints: 5,
    cookieEnabled: true,
    onLine: true,
    plugins: [],
    mimeTypes: [],
    webdriver: false,
  };

  for (const [key, value] of Object.entries({
    window: globalThis,
    self: globalThis,
    global: globalThis,
    document,
    navigator,
    location: loc,
    localStorage: storage,
    sessionStorage: storage,
    screen: {
      width: 390,
      height: 844,
      availWidth: 390,
      availHeight: 844,
      colorDepth: 24,
      pixelDepth: 24,
    },
    innerWidth: 390,
    innerHeight: 844,
    devicePixelRatio: 3,
    crypto: crypto.webcrypto,
    performance: {
      now: () => Date.now(),
      timing: { navigationStart: Date.now() - 1000 },
    },
  })) {
    setGlobal(key, value);
  }

  globalThis.addEventListener = function () {};
  globalThis.removeEventListener = function () {};
  globalThis.dispatchEvent = function () {};
  globalThis.btoa = (value) =>
    Buffer.from(String(value), "binary").toString("base64");
  globalThis.atob = (value) =>
    Buffer.from(String(value), "base64").toString("binary");
}

(async () => {
  const input = JSON.parse(process.argv[1]);
  setupBrowser(input.page_url, input.lang || "en");

  globalThis.AntiIn = require(input.sdk_paths.antiin);
  require(input.sdk_paths.csrandom);
  require(input.sdk_paths.signature);

  const headers = input.headers;
  const anti = await AntiIn.getAllEncrypted(AntiIn.Channel.M, {
    collect_crosspage: false,
    version: input.anti_version || "1.8.0",
  });
  if (anti) headers["Anti-In"] = anti;

  headers["x-gw-auth"] = await _SHEIN_CALC_SIGNATURE_(input.path);
  const query = (input.path.split("?")[1] || "").replace(/'/g, "%27");
  headers["x-cs-random"] = CSRandom.rand(query, input.body || "", headers);

  console.log(JSON.stringify(headers));
})().catch((error) => {
  console.error(error && error.stack ? error.stack : String(error));
  process.exit(1);
});
"""


def extract_goods_id(shein_url: str) -> str:
    decoded = unquote(shein_url)

    patterns = [
        r"-p-(\d+)\.html",
        r"[?&]goods_id=(\d+)",
        r"[?&]goodsId=(\d+)",
    ]

    for pattern in patterns:
        match = re.search(pattern, decoded)
        if match:
            return match.group(1)

    raise ValueError("Could not find SHEIN goods_id in URL.")


def extract_region(original_url: str) -> str:
    parsed = urlparse(original_url)
    host = parsed.netloc.lower()

    if host.endswith(".shein.com"):
        region = host.split(".")[0]
        if region and region not in {"www", "us", "eur", "m"}:
            return region

    path_parts = [part for part in parsed.path.split("/") if part]
    if host == "m.shein.com" and path_parts:
        return path_parts[0]

    return ""


def extract_mall_code(original_url: str) -> str:
    parsed = urlparse(original_url)

    for key, value in parse_qsl(parsed.query, keep_blank_values=True):
        if key.lower() == "mallcode" and value:
            return value

    return "1"


def extract_search_terms(original_url: str) -> str:
    parsed = urlparse(original_url)

    for key, value in parse_qsl(parsed.query, keep_blank_values=True):
        if key == "src_identifier":
            decoded = unquote(value)
            match = re.search(r"(?:^|`)sc=([^`]+)", decoded)
            if match:
                return clean_text(match.group(1))

    slug = os.path.basename(parsed.path)
    slug = re.sub(r"-p-\d+\.html$", "", slug)
    slug = slug.replace("-", " ")
    slug = re.sub(r"\b\d+\b", " ", slug)
    return clean_text(slug)[:150]


def cleaned_product_url(original_url: str) -> str:
    parsed = urlparse(original_url)
    allowed_query_keys = {
        "goods_id",
        "goodsId",
        "mallCode",
        "skucode",
        "skuCode",
        "imgRatio",
        "currency",
    }
    clean_query = [
        (key, value)
        for key, value in parse_qsl(parsed.query, keep_blank_values=True)
        if key in allowed_query_keys and value
    ]

    return urlunparse(
        (
            parsed.scheme or "https",
            parsed.netloc,
            parsed.path,
            "",
            urlencode(clean_query),
            "",
        )
    )


def build_candidate_urls(original_url: str) -> list[str]:
    clean_original = cleaned_product_url(original_url)
    urls = [clean_original, original_url]

    parsed = urlparse(clean_original)
    host = parsed.netloc.lower()

    # Example:
    # https://ch.shein.com/product-p-123.html
    # -> https://m.shein.com/ch/product-p-123.html
    if host.endswith(".shein.com") and not host.startswith("m."):
        region = host.split(".")[0]

        if region not in {"www", "us", "eur"}:
            mobile_path = f"/{region}{parsed.path}"
        else:
            mobile_path = parsed.path

        mobile = urlunparse(
            (
                parsed.scheme or "https",
                "m.shein.com",
                mobile_path,
                parsed.params,
                parsed.query,
                parsed.fragment,
            )
        )
        urls.append(mobile)

    # Deduplicate while preserving order.
    result = []
    seen = set()

    for url in urls:
        if url not in seen:
            seen.add(url)
            result.append(url)

    return result


def make_session():
    if curl_requests:
        return curl_requests.Session(impersonate="safari184")

    return requests.Session()


def mobile_shell_url(original_url: str) -> str:
    for url in reversed(build_candidate_urls(original_url)):
        if urlparse(url).netloc.lower() == "m.shein.com":
            return url

    parsed = urlparse(cleaned_product_url(original_url))
    region = extract_region(original_url)
    prefix = f"/{region}" if region else ""
    path = parsed.path

    if prefix and not path.startswith(prefix + "/"):
        path = prefix + path

    return urlunparse(
        (
            "https",
            "m.shein.com",
            path,
            "",
            parsed.query,
            "",
        )
    )


def regex_first(raw: str, patterns: list[str], default: str = "") -> str:
    for pattern in patterns:
        match = re.search(pattern, raw, flags=re.S)
        if match:
            return html.unescape(match.group(1))

    return default


def normalize_asset_url(url: str) -> str:
    url = html.unescape(url).replace("\\/", "/").strip()

    if url.startswith("//"):
        return "https:" + url

    return url


def find_script_asset(raw_html: str, keyword: str, default_url: str) -> str:
    patterns = [
        rf"""(?:src|href)=["']((?://|https://)[^"']*{re.escape(keyword)}[^"']*?\.js[^"']*)["']""",
        rf"""["']((?://|https://)[^"']*{re.escape(keyword)}[^"']*?\.js[^"']*)["']""",
    ]

    for pattern in patterns:
        value = regex_first(raw_html, [pattern])
        if value:
            return normalize_asset_url(value)

    return default_url


def parse_shein_common_info(raw_html: str, fallback_region: str = "") -> dict[str, str]:
    lang_path = regex_first(
        raw_html,
        [r'"langPath"\s*:\s*"([^"]*)"', r"langPath\s*:\s*'([^']*)'"],
        f"/{fallback_region}" if fallback_region else "",
    )

    return {
        "lang_path": lang_path,
        "lang": regex_first(
            raw_html,
            [r'"appLanguage"\s*:\s*"([^"]*)"', r"appLanguage\s*:\s*'([^']*)'"],
            "en",
        ),
        "currency": regex_first(
            raw_html,
            [r'"currency"\s*:\s*"([^"]*)"', r"currency\s*:\s*'([^']*)'"],
            "USD",
        ),
        "site_uid": regex_first(
            raw_html,
            [r'"SiteUID"\s*:\s*"([^"]*)"', r"SiteUID\s*:\s*'([^']*)'"],
            "",
        ),
        "web_version": regex_first(
            raw_html,
            [r'"WEB_VERSION"\s*:\s*"([^"]*)"', r"WEB_VERSION\s*:\s*'([^']*)'"],
            "",
        ),
        "x_ad_flag": regex_first(
            raw_html,
            [r'"xAdFlag"\s*:\s*"([^"]*)"', r"xAdFlag\s*:\s*'([^']*)'"],
            "",
        ),
        "csrf": regex_first(
            raw_html,
            [r'"csrf_token"\s*:\s*"([^"]*)"', r"csrf_token\s*:\s*'([^']*)'"],
            "",
        ),
        "signature_url": normalize_asset_url(
            regex_first(
                raw_html,
                [r'"SIG_FILE_NAME"\s*:\s*"([^"]+)"', r"SIG_FILE_NAME\s*:\s*'([^']+)'"],
                "",
            )
        ),
        "anti_version": regex_first(
            raw_html,
            [r'"anti"\s*:\s*"([^"]*)"', r"anti\s*:\s*'([^']*)'"],
            "1.8.0",
        ),
        "oest": regex_first(
            raw_html,
            [r'ssrOest\s*:\s*"([^"]*)"', r"ssrOest\s*:\s*'([^']*)'"],
            "",
        ),
        "antiin_url": find_script_asset(raw_html, "antiin", DEFAULT_ANTIIN_URL),
        "csrandom_url": find_script_asset(raw_html, "csrandom", DEFAULT_CSRANDOM_URL),
    }


def fetch_shein_common_info(original_url: str, session, debug: bool = False):
    region = extract_region(original_url)
    shell_url = mobile_shell_url(original_url)
    candidates = [shell_url, cleaned_product_url(original_url)]

    seen = set()
    for url in candidates:
        if url in seen:
            continue
        seen.add(url)

        if debug:
            print(f"[debug] fetching SHEIN shell config: {url}", file=sys.stderr)

        try:
            response = session.get(
                url,
                headers={
                    **HEADERS,
                    "Accept-Language": "de-CH,de;q=0.9,en-US;q=0.8,en;q=0.7",
                },
                timeout=45,
                allow_redirects=True,
            )
        except Exception as exc:
            if debug:
                print(f"[debug] shell config request failed: {exc}", file=sys.stderr)
            continue

        if debug:
            print(
                f"[debug] shell status={response.status_code} final_url={response.url}",
                file=sys.stderr,
            )

        if response.status_code >= 500:
            continue

        config = parse_shein_common_info(response.text, fallback_region=region)
        if config.get("signature_url") and config.get("web_version"):
            return config, shell_url, response.url

    return None, shell_url, None


def cache_shein_sdk(url: str, label: str, session, debug: bool = False) -> str:
    if not url:
        raise RuntimeError(f"Missing SHEIN {label} SDK URL.")

    SDK_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha1(url.encode("utf-8")).hexdigest()[:14]
    path = SDK_CACHE_DIR / f"{label}-{digest}.js"

    if path.exists() and path.stat().st_size > 1000:
        return str(path)

    if debug:
        print(f"[debug] downloading SHEIN {label} SDK: {url}", file=sys.stderr)

    try:
        response = session.get(url, headers=HEADERS, timeout=45, allow_redirects=True)
        response.raise_for_status()
    except Exception as exc:
        raise RuntimeError(f"Could not download SHEIN {label} SDK: {exc}") from exc

    path.write_bytes(response.content)

    if path.stat().st_size <= 1000:
        raise RuntimeError(f"Downloaded SHEIN {label} SDK is unexpectedly small.")

    return str(path)


def ensure_shein_sdk_paths(config: dict[str, str], session, debug: bool = False) -> dict[str, str]:
    return {
        "antiin": cache_shein_sdk(config["antiin_url"], "antiin", session, debug),
        "csrandom": cache_shein_sdk(config["csrandom_url"], "csrandom", session, debug),
        "signature": cache_shein_sdk(config["signature_url"], "signature", session, debug),
    }


def local_timezone_header() -> str:
    offset = datetime.now().astimezone().utcoffset()

    if offset is None:
        return "GMT+0"

    total_minutes = int(offset.total_seconds() // 60)
    sign = "+" if total_minutes >= 0 else "-"
    total_minutes = abs(total_minutes)
    hours, minutes = divmod(total_minutes, 60)

    if minutes:
        return f"GMT{sign}{hours}:{minutes:02d}"

    return f"GMT{sign}{hours}"


def build_signed_shein_headers(
    path: str,
    page_url: str,
    config: dict[str, str],
    sdk_paths: dict[str, str],
    debug: bool = False,
) -> dict[str, str] | None:
    if not shutil.which("node"):
        if debug:
            print("[debug] node is not installed; cannot run SHEIN signer", file=sys.stderr)
        return None

    headers = {
        "Accept": "application/json, text/plain, */*",
        "x-requested-with": "XMLHttpRequest",
        "timezone": local_timezone_header(),
        "armorToken": "",
        "x-oest": config.get("oest", ""),
        "webVersion": config.get("web_version", ""),
        "x-ad-flag": config.get("x_ad_flag", ""),
    }

    if config.get("csrf"):
        headers["x-csrf-token"] = config["csrf"]

    payload = {
        "path": path,
        "page_url": page_url,
        "lang": config.get("lang", "en"),
        "anti_version": config.get("anti_version", "1.8.0"),
        "headers": headers,
        "sdk_paths": sdk_paths,
        "body": "",
    }

    try:
        process = subprocess.run(
            ["node", "-e", SHEIN_SIGNER_JS, json.dumps(payload)],
            check=True,
            capture_output=True,
            text=True,
            timeout=20,
        )
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        if debug:
            stderr = getattr(exc, "stderr", "") or str(exc)
            print(f"[debug] SHEIN signer failed: {stderr}", file=sys.stderr)
        return None

    try:
        return json.loads(process.stdout)
    except json.JSONDecodeError:
        if debug:
            print("[debug] SHEIN signer returned non-JSON output", file=sys.stderr)
        return None


def build_bff_static_detail_path(config: dict[str, str], goods_id: str, mall_code: str) -> str:
    params = [
        ("_ver", "1.1.8"),
        ("_lang", config.get("lang") or "en"),
        ("priorityMallType", ""),
        ("skcPriceType", ""),
        ("goods_id", goods_id),
        ("mall_code", mall_code),
        ("isAppointMall", ""),
        ("isHideEstimatePriceInfo", "0"),
        ("specialSceneType", "0"),
        ("sceneFlag", ""),
        ("showSkcSquareImg", "0"),
    ]
    return "/bff-api/product/get_goods_detail_static_data_v2?" + urlencode(params)


def fetch_shein_bff_product_json(
    original_url: str,
    goods_id: str,
    session,
    debug: bool = False,
) -> tuple[object | None, str | None, str | None]:
    config, shell_url, final_shell_url = fetch_shein_common_info(
        original_url,
        session,
        debug=debug,
    )

    if not config:
        return None, None, "could not read SHEIN shell config"

    try:
        sdk_paths = ensure_shein_sdk_paths(config, session, debug=debug)
    except RuntimeError as exc:
        return None, None, str(exc)

    mall_code = extract_mall_code(original_url)
    path = build_bff_static_detail_path(config, goods_id, mall_code)
    signed_headers = build_signed_shein_headers(
        path,
        shell_url,
        config,
        sdk_paths,
        debug=debug,
    )

    if not signed_headers:
        return None, None, "could not generate SHEIN signed headers"

    url = "https://m.shein.com" + path
    headers = {
        **signed_headers,
        "User-Agent": USER_AGENT,
        "Referer": shell_url,
        "Origin": "https://m.shein.com",
        "Accept-Language": "de-CH,de;q=0.9,en-US;q=0.8,en;q=0.7",
        "sec-fetch-site": "same-origin",
        "sec-fetch-mode": "cors",
        "sec-fetch-dest": "empty",
    }

    if debug:
        shell_note = f" shell_final={final_shell_url}" if final_shell_url else ""
        print(f"[debug] trying signed BFF: {url}{shell_note}", file=sys.stderr)

    try:
        response = session.get(url, headers=headers, timeout=45, allow_redirects=True)
    except Exception as exc:
        return None, None, f"signed BFF request failed: {exc}"

    if debug:
        print(
            f"[debug] signed BFF status={response.status_code} final_url={response.url}",
            file=sys.stderr,
        )

    text = response.text.strip()

    if response.status_code >= 400:
        return None, response.url, f"signed BFF returned HTTP {response.status_code}: {text[:200]}"

    try:
        data = response.json()
    except ValueError:
        return None, response.url, "signed BFF returned non-JSON data"

    code = str(data.get("code", "")) if isinstance(data, dict) else ""
    if code == "836100":
        sub_code = data.get("sub_code") or data.get("info", {}).get("sub_code")
        return None, response.url, f"SHEIN risk challenge {sub_code or ''}".strip()

    return data, response.url, None


def fetch_html(
    url: str,
    debug: bool = False,
    session: requests.Session | None = None,
) -> tuple[str | None, str | None]:
    client = session or requests.Session()
    request_urls = [url]

    for request_url in request_urls:
        try:
            response = client.get(
                request_url,
                headers=HEADERS,
                timeout=45,
                allow_redirects=True,
            )
        except Exception as exc:
            if debug:
                print(f"[debug] request failed: {exc}", file=sys.stderr)
            continue

        if debug:
            print(
                f"[debug] status={response.status_code} final_url={response.url}",
                file=sys.stderr,
            )

        if response.status_code >= 400:
            continue

        text_lower = response.text.lower()
        final_lower = response.url.lower()

        blocked_signals = [
            "/risk/action/limit",
            "too many requests",
            "robot check",
            "access denied",
            "captcha",
            "js_challenge",
        ]

        if any(signal in text_lower or signal in final_lower for signal in blocked_signals):
            if debug:
                print("[debug] blocked/risk page detected", file=sys.stderr)
            continue

        return response.text, response.url

    return None, None


def fetch_json(
    url: str,
    referer: str,
    debug: bool = False,
    session: requests.Session | None = None,
) -> tuple[object | None, str | None]:
    client = session or requests.Session()
    headers = {**XHR_HEADERS, "Referer": referer}

    try:
        response = client.get(
            url,
            headers=headers,
            timeout=30,
            allow_redirects=True,
        )
    except Exception as exc:
        if debug:
            print(f"[debug] json request failed: {exc}", file=sys.stderr)
        return None, None

    if debug:
        print(
            f"[debug] json status={response.status_code} final_url={response.url}",
            file=sys.stderr,
        )

    if response.status_code >= 400:
        return None, response.url

    content_type = response.headers.get("Content-Type", "").lower()
    text = response.text.strip()

    if "json" not in content_type and not text.startswith(("{", "[")):
        return None, response.url

    try:
        return response.json(), response.url
    except ValueError:
        if debug:
            print("[debug] response looked non-json after parsing", file=sys.stderr)
        return None, response.url


def clean_text(value: str | None) -> str:
    if not value:
        return ""

    value = html.unescape(value)
    value = re.sub(r"\s+", " ", value)
    return value.strip()


def normalize_for_match(value: str) -> str:
    value = clean_text(value).lower()
    value = re.sub(r"[^a-z0-9äöüßàâçéèêëîïôùûñáíóú]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def get_product_title(soup: BeautifulSoup) -> str:
    selectors = [
        ("meta", {"property": "og:title"}),
        ("meta", {"name": "title"}),
        ("h1", {}),
    ]

    for tag_name, attrs in selectors:
        tag = soup.find(tag_name, attrs=attrs)

        if not tag:
            continue

        value = tag.get("content") if tag.name == "meta" else tag.get_text(" ")
        value = clean_text(value)

        if value:
            value = re.sub(r"\s*\|\s*SHEIN.*$", "", value, flags=re.I)
            return value.strip()

    if soup.title:
        value = clean_text(soup.title.get_text(" "))
        value = re.sub(r"\s*\|\s*SHEIN.*$", "", value, flags=re.I)
        return value.strip()

    return ""


def token_overlap_score(context: str, title: str) -> int:
    context_tokens = set(normalize_for_match(context).split())
    title_tokens = set(normalize_for_match(title).split())

    ignored = {
        "the", "and", "for", "with", "und", "für", "mit", "oder",
        "de", "la", "le", "les", "des", "une", "ein", "eine",
        "image", "overview", "übersicht", "verschiedenfarbig",
    }

    context_tokens = {t for t in context_tokens if len(t) >= 3 and t not in ignored}
    title_tokens = {t for t in title_tokens if len(t) >= 3 and t not in ignored}

    return len(context_tokens & title_tokens)


def normalize_image_url(url: str) -> str:
    url = html.unescape(url)
    url = url.replace("\\/", "/")
    url = url.replace("\\u002F", "/")
    url = url.replace("\\u002f", "/")
    url = url.strip()

    if url.startswith("//"):
        url = "https:" + url

    url = url.rstrip(".,;:'\")]}")

    return url


def is_shein_cdn_image(url: str) -> bool:
    lower = url.lower()
    return "img.ltwebstatic.com" in lower or "img.shein.com" in lower


def has_bad_context(value: str) -> bool:
    value = normalize_for_match(value)

    for word in BAD_CONTEXT_WORDS:
        if word in value:
            return True

    return False


def extract_urls_from_srcset(srcset: str) -> list[str]:
    urls = []

    for part in srcset.split(","):
        candidate = part.strip().split(" ")[0].strip()
        if candidate:
            urls.append(candidate)

    return urls


def image_key(url: str) -> str:
    parsed = urlparse(url)
    path = parsed.path

    # Group same image with different thumbnail sizes.
    path = re.sub(r"_thumbnail_[^./]+", "_thumbnail_SIZE", path)
    path = re.sub(r"\.(?:webp|avif|jpe?g|png)$", "", path, flags=re.I)

    return path


def image_quality_score(url: str) -> int:
    lower = url.lower()
    score = 0

    size_match = re.search(r"_thumbnail_(\d+)x", lower)
    if size_match:
        score += int(size_match.group(1))

    if "_900x" in lower or "_900x." in lower:
        score += 900

    if "_800x" in lower or "_800x." in lower:
        score += 800

    if ".webp" in lower:
        score += 20
    elif ".avif" in lower:
        score += 20
    elif ".jpg" in lower or ".jpeg" in lower or ".png" in lower:
        score += 10

    return score


def image_context_score(context: str) -> int:
    context = normalize_for_match(context)
    score = 0

    for hint in PRODUCT_JSON_HINTS:
        if hint in context:
            score += 20

    for hint in ["goods", "product", "detail", "main", "gallery", "origin", "spu", "sku"]:
        if hint in context:
            score += 10

    if has_bad_context(context):
        score -= 100

    return score


def add_image(result: OrderedDict, url: str, order: int, context: str):
    url = normalize_image_url(url)

    if not is_shein_cdn_image(url):
        return

    if has_bad_context(url + " " + context):
        return

    key = image_key(url)

    existing = result.get(key)

    if not existing:
        result[key] = {
            "url": url,
            "order": order,
            "quality": image_quality_score(url),
            "context_quality": image_context_score(context),
        }
        return

    url_score = image_quality_score(url)
    context_score = image_context_score(context)

    if (context_score, url_score) > (existing.get("context_quality", 0), existing["quality"]):
        existing["url"] = url
        existing["quality"] = url_score
        existing["context_quality"] = context_score


def walk_json_images(data, result: OrderedDict, path: str = "", order_start: int = 20_000) -> int:
    order = order_start

    if isinstance(data, dict):
        for key, value in data.items():
            next_path = f"{path}.{key}" if path else str(key)
            key_norm = normalize_for_match(str(key))

            if isinstance(value, str):
                urls = IMAGE_URL_RE.findall(value)
                if is_shein_cdn_image(value):
                    urls.append(value)

                if urls and (
                    any(hint in key_norm for hint in PRODUCT_JSON_HINTS)
                    or any(word in key_norm for word in ["img", "image", "gallery", "spu", "sku"])
                ):
                    for url in urls:
                        add_image(result, url, order, next_path)
                        order += 1

            elif isinstance(value, (dict, list)):
                order = walk_json_images(value, result, next_path, order)

    elif isinstance(data, list):
        for index, value in enumerate(data):
            order = walk_json_images(value, result, f"{path}[{index}]", order)

    return order


def extract_json_script_images(soup: BeautifulSoup, result: OrderedDict):
    for script in soup.find_all("script"):
        raw = script.string or script.get_text()
        raw = raw.strip()

        if not raw or "img." not in raw and "ltwebstatic" not in raw:
            continue

        if script.get("type", "").lower().endswith("json"):
            candidates = [raw]
        else:
            candidates = []
            for match in re.finditer(r"=\s*({.*?})\s*;?\s*$", raw, flags=re.S):
                candidates.append(match.group(1))

        for candidate in candidates:
            try:
                data = json.loads(candidate)
            except Exception:
                continue

            walk_json_images(data, result)


def extract_jsonld_images(soup: BeautifulSoup, result: OrderedDict):
    order = 0

    for script in soup.find_all("script", attrs={"type": re.compile("ld\\+json", re.I)}):
        raw = script.string or script.get_text()
        raw = clean_text(raw)

        if not raw:
            continue

        try:
            data = json.loads(raw)
        except Exception:
            continue

        stack = [data]

        while stack:
            item = stack.pop()

            if isinstance(item, dict):
                item_type = item.get("@type", "")

                if isinstance(item_type, list):
                    item_type_text = " ".join(str(x) for x in item_type)
                else:
                    item_type_text = str(item_type)

                if "product" in item_type_text.lower():
                    image_value = item.get("image")

                    if isinstance(image_value, str):
                        add_image(result, image_value, order, "jsonld product image")

                    elif isinstance(image_value, list):
                        for image_url in image_value:
                            if isinstance(image_url, str):
                                add_image(result, image_url, order, "jsonld product image")
                                order += 1

                stack.extend(item.values())

            elif isinstance(item, list):
                stack.extend(item)


def extract_contextual_images(soup: BeautifulSoup, title: str, result: OrderedDict):
    order = 0

    for tag in soup.find_all(["img", "source", "a", "meta", "link"]):
        context_parts = []

        for attr in ["alt", "title", "aria-label", "content"]:
            if tag.get(attr):
                context_parts.append(tag.get(attr))

        if tag.name == "a":
            context_parts.append(tag.get_text(" "))

        parent = tag.parent
        if parent:
            for attr in ["class", "id", "data-testid"]:
                value = parent.get(attr)
                if isinstance(value, list):
                    context_parts.append(" ".join(value))
                elif value:
                    context_parts.append(str(value))

        context = clean_text(" ".join(context_parts))

        urls = []

        for attr in ["src", "data-src", "href", "content"]:
            value = tag.get(attr)
            if value:
                urls.append(value)

        srcset = tag.get("srcset")
        if srcset:
            urls.extend(extract_urls_from_srcset(srcset))

        if not urls:
            continue

        context_lower = normalize_for_match(context)

        looks_like_gallery = any(
            word in context_lower
            for word in [
                "overview",
                "uebersicht",
                "übersicht",
                "product image",
                "gallery",
                "thumbnail",
                "product-intro",
                "goods",
            ]
        )

        overlap = token_overlap_score(context, title)

        accepts_context = False

        if title and overlap >= 6:
            accepts_context = True

        if title and looks_like_gallery and overlap >= 3:
            accepts_context = True

        # Meta og:image is product image on product pages.
        if tag.name == "meta" and tag.get("property", "").lower() == "og:image":
            accepts_context = True

        if not accepts_context:
            continue

        for url in urls:
            add_image(result, url, order, context)

        order += 1


def extract_script_window_images(raw_html: str, goods_id: str, result: OrderedDict):
    normalized = html.unescape(raw_html)
    normalized = normalized.replace("\\/", "/")
    normalized = normalized.replace("\\u002F", "/")
    normalized = normalized.replace("\\u002f", "/")

    order = 10_000

    for match in IMAGE_URL_RE.finditer(normalized):
        url = normalize_image_url(match.group(0))

        start = max(0, match.start() - 700)
        end = min(len(normalized), match.end() + 700)
        window = normalized[start:end]
        window_norm = normalize_for_match(window)

        if has_bad_context(window_norm):
            continue

        goods_id_near = goods_id in window

        product_hint_near = any(hint in window_norm for hint in PRODUCT_JSON_HINTS)

        if not goods_id_near and not product_hint_near:
            continue

        add_image(result, url, order, window_norm)
        order += 1


def extract_product_images(raw_html: str, goods_id: str) -> tuple[str, list[str]]:
    soup = BeautifulSoup(raw_html, "html.parser")
    title = get_product_title(soup)

    result = OrderedDict()

    extract_jsonld_images(soup, result)
    extract_json_script_images(soup, result)
    extract_contextual_images(soup, title, result)
    extract_script_window_images(raw_html, goods_id, result)

    ordered = sorted(result.values(), key=lambda x: x["order"])
    images = [item["url"] for item in ordered]

    return title, images


def build_api_candidate_urls(original_url: str, goods_id: str) -> list[str]:
    region = extract_region(original_url)
    mall_code = extract_mall_code(original_url)
    prefix = f"/{region}" if region else ""
    base = "https://m.shein.com"
    common = {
        "_ver": "1.1.8",
        "_lang": "en",
        "goods_id": goods_id,
        "goodsId": goods_id,
        "mallCode": mall_code,
        "mall_code": mall_code,
        "currency": "USD",
        "fromSpa": "1",
        "template": "0",
        "withI18n": "0",
    }

    endpoint_params = [
        (f"{base}{prefix}/api/productInfo/productDetail/get", common),
        (f"{base}{prefix}/api/productInfo/quickView/get", common),
        (f"{base}{prefix}/api/productInfo/quickViewAsync/get", common),
        (f"{base}{prefix}/api/productAtom/atomicInfo/get", common),
        (f"{base}{prefix}/api/productList/info/get", common),
    ]

    urls = []
    for endpoint, params in endpoint_params:
        urls.append(f"{endpoint}?{urlencode(params)}")

    search_terms = extract_search_terms(original_url)
    if search_terms:
        search_params = {
            "_ver": "1.1.8",
            "_lang": "en",
            "type": "search",
            "routeId": search_terms,
            "requestType": "firstload",
            "page": "1",
            "i18n": "1",
        }
        urls.extend(
            [
                f"{base}{prefix}/api/search/products/by_keywords?{urlencode(search_params)}",
                f"{base}{prefix}/api/productList/info/get?{urlencode(search_params)}",
            ]
        )

    return urls


def extract_product_images_from_json(data, goods_id: str) -> tuple[str, list[str]]:
    result = OrderedDict()
    walk_json_images(data, result)

    title = find_preferred_json_title(data, goods_id)
    stack = [data]
    title_keys = {"goods_name", "goodsname", "product_name", "productname", "title", "name"}

    while stack:
        item = stack.pop()

        if isinstance(item, dict):
            for key, value in item.items():
                key_norm = normalize_for_match(str(key)).replace(" ", "_")

                if not title and key_norm in title_keys and isinstance(value, str):
                    title = clean_text(value)

                if isinstance(value, (dict, list)):
                    stack.append(value)

        elif isinstance(item, list):
            stack.extend(item)

    ordered = sorted(result.values(), key=lambda x: x["order"])
    images = [item["url"] for item in ordered]

    return title, images


def find_preferred_json_title(data, goods_id: str) -> str:
    if isinstance(data, dict):
        info = data.get("info")
        if isinstance(info, dict):
            product_info = info.get("productInfo")
            if isinstance(product_info, dict):
                for key in ["goods_name", "goodsName", "product_name", "productName"]:
                    value = product_info.get(key)
                    if isinstance(value, str) and value.strip():
                        return clean_text(value)

        product = data.get("product")
        if isinstance(product, dict):
            value = product.get("goods_name") or product.get("name")
            if isinstance(value, str) and value.strip():
                return clean_text(value)

    return ""


def add_shein_json_image(
    result: OrderedDict,
    value,
    order: int,
    context: str,
) -> int:
    if isinstance(value, str):
        add_image(result, value, order, context)
        return order + 1

    if isinstance(value, dict):
        for key in [
            "origin_image",
            "originImage",
            "goods_img",
            "goodsImg",
            "thumb",
            "image",
            "url",
        ]:
            if key in value:
                order = add_shein_json_image(result, value[key], order, f"{context}.{key}")

    elif isinstance(value, list):
        for item in value:
            order = add_shein_json_image(result, item, order, context)

    return order


def extract_shein_bff_product_images(data, goods_id: str) -> tuple[str, list[str]]:
    result = OrderedDict()
    title = find_preferred_json_title(data, goods_id)

    product_info = {}
    if isinstance(data, dict):
        info = data.get("info")
        if isinstance(info, dict) and isinstance(info.get("productInfo"), dict):
            product_info = info["productInfo"]

    order = 0

    color_images = product_info.get("allColorDetailImages")
    if isinstance(color_images, dict):
        order = add_shein_json_image(
            result,
            color_images.get(goods_id) or color_images.get(str(goods_id)),
            order,
            "productInfo.allColorDetailImages",
        )

        for key, value in color_images.items():
            if str(key) != str(goods_id):
                order = add_shein_json_image(
                    result,
                    value,
                    order,
                    "productInfo.allColorDetailImages.other",
                )

    current_skc = product_info.get("currentSkcImgInfo")
    if isinstance(current_skc, dict):
        for key in ["skcImages", "spuImages", "images"]:
            order = add_shein_json_image(
                result,
                current_skc.get(key),
                order,
                f"productInfo.currentSkcImgInfo.{key}",
            )

    for key in ["goods_img", "goods_thumb", "goods_img_url", "goodsImage"]:
        order = add_shein_json_image(result, product_info.get(key), order, f"productInfo.{key}")

    walk_json_images(data, result, order_start=20_000)

    ordered = sorted(result.values(), key=lambda x: x["order"])
    images = [item["url"] for item in ordered]

    return title, images


def guess_extension(url: str, content_type: str) -> str:
    path = urlparse(url).path.lower()
    ext = os.path.splitext(path)[1]

    if ext in {".jpg", ".jpeg", ".png", ".webp", ".avif"}:
        return ext

    content_type = content_type.lower()

    if "webp" in content_type:
        return ".webp"

    if "avif" in content_type:
        return ".avif"

    if "png" in content_type:
        return ".png"

    if "jpeg" in content_type or "jpg" in content_type:
        return ".jpg"

    return ".img"


def download_images(image_urls: list[str], out_dir: str) -> list[str]:
    os.makedirs(out_dir, exist_ok=True)

    saved = []

    for index, image_url in enumerate(image_urls, start=1):
        try:
            response = requests.get(
                image_url,
                headers=HEADERS,
                timeout=30,
            )
            response.raise_for_status()
        except requests.RequestException:
            continue

        ext = guess_extension(image_url, response.headers.get("Content-Type", ""))
        path = os.path.join(out_dir, f"product_image_{index:03d}{ext}")

        with open(path, "wb") as f:
            f.write(response.content)

        saved.append(path)

    return saved


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Extract real product images from a normal SHEIN product URL."
    )

    parser.add_argument("url", help="Normal SHEIN product URL")
    parser.add_argument("--download", action="store_true", help="Download images locally")
    parser.add_argument("--out", default="shein_product_images", help="Output folder for downloads")
    parser.add_argument("--json", action="store_true", help="Print JSON output")
    parser.add_argument("--debug", action="store_true", help="Print debug info")

    args = parser.parse_args()

    try:
        goods_id = extract_goods_id(args.url)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    final_source = None
    final_title = ""
    final_images = []
    last_error = ""
    session = make_session()

    data, final_url, error = fetch_shein_bff_product_json(
        args.url,
        goods_id,
        session,
        debug=args.debug,
    )

    if data is not None:
        title, images = extract_shein_bff_product_images(data, goods_id)

        if args.debug:
            print(f"[debug] signed BFF title: {title}", file=sys.stderr)
            print(f"[debug] signed BFF product images found: {len(images)}", file=sys.stderr)

        if images:
            final_source = final_url
            final_title = title
            final_images = images
    elif error:
        last_error = error
        if args.debug:
            print(f"[debug] signed BFF failed: {error}", file=sys.stderr)

    for candidate_url in [] if final_images else build_candidate_urls(args.url):
        if args.debug:
            print(f"[debug] trying: {candidate_url}", file=sys.stderr)

        raw_html, final_url = fetch_html(
            candidate_url,
            debug=args.debug,
            session=session,
        )

        if not raw_html:
            continue

        title, images = extract_product_images(raw_html, goods_id)

        if args.debug:
            print(f"[debug] title: {title}", file=sys.stderr)
            print(f"[debug] product images found: {len(images)}", file=sys.stderr)

        if images:
            final_source = final_url or candidate_url
            final_title = title
            final_images = images
            break

    if not final_images:
        referer = cleaned_product_url(args.url)

        for api_url in build_api_candidate_urls(args.url, goods_id):
            if args.debug:
                print(f"[debug] trying API: {api_url}", file=sys.stderr)

            data, final_url = fetch_json(
                api_url,
                referer=referer,
                debug=args.debug,
                session=session,
            )

            if data is None:
                continue

            title, images = extract_product_images_from_json(data, goods_id)

            if args.debug:
                print(f"[debug] api title: {title}", file=sys.stderr)
                print(f"[debug] api product images found: {len(images)}", file=sys.stderr)

            if images:
                final_source = final_url or api_url
                final_title = title
                final_images = images
                break

    output = {
        "goods_id": goods_id,
        "source": final_source,
        "title": final_title,
        "image_count": len(final_images),
        "images": final_images,
    }

    if args.download and final_images:
        output["saved_files"] = download_images(final_images, args.out)

    if args.json:
        print(json.dumps(output, indent=2, ensure_ascii=False))
    else:
        print(f"goods_id: {goods_id}")
        print(f"source: {final_source or 'none'}")
        print(f"title: {final_title or 'none'}")
        print(f"product images found: {len(final_images)}")

        for image_url in final_images:
            print(image_url)

        if args.download:
            print("")
            print(f"downloaded files: {len(output.get('saved_files', []))}")
            for path in output.get("saved_files", []):
                print(path)

    if not final_images:
        detail = f" Last local BFF error: {last_error}." if last_error else ""
        print(
            "\nNo product images found. SHEIN did not expose product data to this local "
            f"HTTP client.{detail}",
            file=sys.stderr,
        )
        return 2

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
