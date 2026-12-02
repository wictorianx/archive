import csv
import json
import random
import re
import time
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

USE_FIREFOX = True
HEADLESS = False  # Hepsiburada ve benzeri korumalı siteler için False daha başarılıdır

# True: yalnızca "no frost" / "nofrost" içerenleri tutar
# False: "statik" ve "low frost" / "lowfrost" içerenleri eler
ONLY_NO_FROST = True

TARGET_URLS = [
    "https://www.hepsiburada.com/ara?q=buzdolabi",
    "https://www.amazon.com.tr/s?k=buzdolabi",
    "https://www.trendyol.com/sr?q=buzdolabi",
    "https://www.n11.com/arama?q=buzdolabi",
    "https://www.mediamarkt.com.tr/tr/search.html?query=buzdolabi",
    "https://www.vatanbilgisayar.com/buzdolabi/",
    "https://www.teknosa.com/arama/?s=buzdolabi",
    "https://www.koctas.com.tr/search?text=buzdolabi",
    "https://www.pazarama.com/ara?q=buzdolabi",
    "https://www.evkur.com.tr/buzdolabi",
    "https://www.migros.com.tr/arama?q=buzdolabi",
    "https://www.a101.com.tr/arama/?q=buzdolabi",
    "https://www.akakce.com/buzdolabi.html",
    "https://www.cimri.com/buzdolaplari",
]

PRICE_RE = re.compile(r"(\d{1,3}(?:\.\d{3})*(?:,\d{1,2})?)\s*(?:TL|₺)\b", re.IGNORECASE)
VOLUME_RE = re.compile(r"\b(\d{2,3}(?:[.,]\d+)?)\s*(?:lt|litre|l)\b", re.IGNORECASE)
NO_FROST_RE = re.compile(r"\bno[\s\-]?frost\b", re.IGNORECASE)
LOW_FROST_RE = re.compile(r"\blow[\s\-]?frost\b", re.IGNORECASE)
STATIC_RE = re.compile(r"\bstatik\b", re.IGNORECASE)

EXCLUDE_KEYWORDS = {
    "kılıf", "kilif", "örtü", "ortu", "lastik", "conta", "raf", "çekmece",
    "cekmece", "kapı kolu", "kapi kolu", "su sebili", "termos", "soğutucu çanta",
    "sogutucu canta", "yedek parça", "yedek parca", "sensör", "sensor", "kart"
}


def parse_tr_price(raw: str) -> float:
    return float(raw.strip().replace(".", "").replace(",", "."))


def extract_volume(text: str) -> float | None:
    matches = VOLUME_RE.findall(text)
    if not matches:
        return None
    vols = []
    for m in matches:
        try:
            v = float(m.replace(",", "."))
            if 35 <= v <= 950:
                vols.append(v)
        except ValueError:
            continue
    return max(vols) if vols else None


def matches_cooling_filter(title: str, full_text: str = "") -> bool:
    combined = f"{title} {full_text}"
    if STATIC_RE.search(combined) or LOW_FROST_RE.search(combined):
        return False
    if ONLY_NO_FROST:
        return bool(NO_FROST_RE.search(title) or NO_FROST_RE.search(full_text))
    return True


def is_valid_fridge(title: str, full_text: str = "") -> bool:
    low = title.lower()
    if any(bad in low for bad in EXCLUDE_KEYWORDS):
        return False
    return matches_cooling_filter(title, full_text)


def normalize_url(base_url: str, href: str | None) -> str:
    if not href:
        return base_url
    href = href.strip()
    if href.startswith(("javascript:", "#")):
        return base_url
    return urljoin(base_url, href)


def extract_from_json_ld(soup: BeautifulSoup, source: str, page_url: str) -> list[dict]:
    items = []
    for script in soup.find_all("script", type="application/ld+json"):
        raw = (script.string or script.get_text() or "").strip()
        if not raw:
            continue
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            continue

        nodes = data if isinstance(data, list) else [data]
        for node in nodes:
            if not isinstance(node, dict):
                continue
            product_list = []
            if node.get("@type") == "ItemList":
                for el in node.get("itemListElement", []):
                    if isinstance(el, dict):
                        product_list.append(el.get("item") if isinstance(el.get("item"), dict) else el)
            elif node.get("@type") == "Product":
                product_list = [node]

            for prod in product_list:
                if not isinstance(prod, dict):
                    continue
                name = str(prod.get("name", "")).strip()
                desc = str(prod.get("description", "")).strip()
                if not name or not is_valid_fridge(name, desc):
                    continue

                vol = extract_volume(f"{name} {desc}")
                if not vol:
                    continue

                offers = prod.get("offers", {})
                if isinstance(offers, list):
                    offers = offers[0] if offers and isinstance(offers[0], dict) else {}
                if not isinstance(offers, dict):
                    continue

                raw_price = offers.get("price") or offers.get("lowPrice")
                if raw_price is None:
                    continue

                try:
                    if isinstance(raw_price, str):
                        price_val = parse_tr_price(raw_price) if ("," in raw_price or "." in raw_price) else float(raw_price)
                    else:
                        price_val = float(raw_price)
                except ValueError:
                    continue

                if price_val < 3000 or price_val > 350000:
                    continue

                url = normalize_url(page_url, prod.get("url") or offers.get("url"))
                tl_per_l = round(price_val / vol, 2)
                if tl_per_l < 15:
                    continue

                items.append({
                    "site": source,
                    "urun": name[:150],
                    "hacim_l": vol,
                    "fiyat_tl": price_val,
                    "tl_per_l": tl_per_l,
                    "link": url,
                })
    return items


def pick_best_price(text: str) -> float | None:
    prices = []
    for pm in PRICE_RE.findall(text):
        try:
            p = parse_tr_price(pm)
            if 3000 <= p <= 350000:
                prices.append(p)
        except ValueError:
            continue
    if not prices:
        return None
    return prices[0]


def extract_from_dom(soup: BeautifulSoup, source: str, page_url: str) -> list[dict]:
    items = []
    candidates = soup.select(
        "div[data-component-type='s-search-result'], "
        "a[href], li[class*='product'], div[class*='product-card'], "
        "div[class*='ProductCard'], article, div[data-test-id*='product']"
    )

    for node in candidates:
        text = " ".join(node.get_text(" ", strip=True).split())
        if not (25 <= len(text) <= 550):
            continue

        vol = extract_volume(text)
        if not vol:
            continue

        price_val = pick_best_price(text)
        if price_val is None:
            continue

        first_price_m = PRICE_RE.search(text)
        title = text[: first_price_m.start()].strip(" -|•/\\") if first_price_m else text[:120]
        if len(title) < 8:
            title = text[:120]

        if not is_valid_fridge(title, text):
            continue

        tl_per_l = round(price_val / vol, 2)
        if tl_per_l < 15:
            continue

        link_el = node if node.name == "a" else node.find("a", href=True)
        href = link_el.get("href") if link_el else None
        url = normalize_url(page_url, href)

        items.append({
            "site": source,
            "urun": title[:150],
            "hacim_l": vol,
            "fiyat_tl": price_val,
            "tl_per_l": tl_per_l,
            "link": url,
        })
    return items


def scrape_all(urls: list[str], output_csv: str = "buzdolabi_nofrost_firefox.csv"):
    all_results = []
    seen_keys = set()

    with sync_playwright() as p:
        launcher = p.firefox if USE_FIREFOX else p.chromium
        launch_kwargs = {"headless": HEADLESS}
        if not USE_FIREFOX:
            launch_kwargs["args"] = ["--no-sandbox"]

        browser = launcher.launch(**launch_kwargs)
        context = browser.new_context(
            viewport={"width": 1440, "height": 900},
            locale="tr-TR",
            timezone_id="Europe/Istanbul",
        )
        page = context.new_page()

        for url in urls:
            domain = urlparse(url).netloc.replace("www.", "")
            print(f"[*] Taranıyor: {domain} -> {url}")

            try:
                resp = page.goto(url, wait_until="domcontentloaded", timeout=45000)
                status = resp.status if resp else "N/A"
                try:
                    page.wait_for_load_state("networkidle", timeout=8000)
                except Exception:
                    pass
                time.sleep(random.uniform(3.0, 5.0))

                for _ in range(6):
                    page.mouse.wheel(0, 1200)
                    time.sleep(random.uniform(0.8, 1.5))

                current_url = page.url
                title = page.title().strip()
                html = page.content()
                soup = BeautifulSoup(html, "html.parser")

                extracted = extract_from_json_ld(soup, domain, current_url)
                if len(extracted) < 5:
                    extracted.extend(extract_from_dom(soup, domain, current_url))

                added = 0
                for item in extracted:
                    dedup_key = (item["site"], item["urun"][:45].lower(), item["fiyat_tl"])
                    if dedup_key not in seen_keys:
                        seen_keys.add(dedup_key)
                        all_results.append(item)
                        added += 1

                if added == 0:
                    print(f"[-] {domain} (HTTP {status}): 0 ürün | Başlık: '{title[:60]}' | URL: {current_url}")
                else:
                    print(f"[+] {domain} (HTTP {status}): {added} benzersiz ürün eklendi.")

            except Exception as e:
                print(f"[!] {domain} hatası: {e}")

        browser.close()

    all_results.sort(key=lambda x: x["tl_per_l"])

    fieldnames = ["site", "urun", "hacim_l", "fiyat_tl", "tl_per_l", "link"]
    with open(output_csv, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(all_results)

    print(f"\nTamamlandı! Toplam {len(all_results)} ürün '{output_csv}' dosyasına kaydedildi.")


if __name__ == "__main__":
    scrape_all(TARGET_URLS)
