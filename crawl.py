#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import json
import time
import random
import sys
import uuid
import base64
from pathlib import Path
from datetime import datetime
from urllib.parse import urlparse, parse_qs, unquote

try:
    from curl_cffi import requests
    print("✓ Using curl_cffi (browser fingerprint simulation)")
except ImportError:
    print("⚠️  curl_cffi not installed, falling back to requests")
    import requests

COOKIE_FILE = "yelp_cookie.txt"

# ============================================
# Cookie Management
# ============================================

def get_cookie_from_console():
    """Read Yelp cookie from console input"""
    print("\n" + "=" * 80)
    print("Please paste your Yelp Cookie")
    print("=" * 80)
    print("\n📌 How to get the Cookie:")
    print("1. Open https://www.yelp.com")
    print("2. Press F12 to open DevTools")
    print("3. Go to the Network tab")
    print("4. Perform any search on Yelp")
    print("5. Find a request named 'snippet'")
    print("6. Open Headers → Request Headers")
    print("7. Copy the full 'cookie:' value")
    print("\nPaste cookie below (type END in a new line to finish):\n")
    
    lines = []
    while True:
        try:
            line = input()
            if line.strip().upper() == 'END':
                break
            lines.append(line)
        except EOFError:
            break
    
    cookie = ''.join(lines).strip()
    
    if len(cookie) < 50:
        print("\n❌ Cookie too short, likely invalid")
        return None
    
    print(f"\n✓ Cookie received (length: {len(cookie)})")
    
    save = input("\nSave cookie to file? (y/n): ").strip().lower()
    if save == 'y':
        save_cookie(cookie)
    
    return cookie

def save_cookie(cookie):
    """Save cookie to file"""
    try:
        with open(COOKIE_FILE, 'w', encoding='utf-8') as f:
            f.write(cookie)
        print(f"✓ Cookie saved to : {COOKIE_FILE}")
    except Exception as e:
        print(f"⚠️  Failed to save cookie: {e}")

def load_cookie_from_file():
    """Load cookie from local file"""
    if Path(COOKIE_FILE).exists():
        try:
            with open(COOKIE_FILE, 'r', encoding='utf-8') as f:
                cookie = f.read().strip()
            if len(cookie) > 50:
                print(f"✓ Loaded cookie from: {COOKIE_FILE}")
                return cookie
        except Exception as e:
            print(f"⚠️  Failed to read cookie file: {e}")
    return None

def parse_cookies(cookie_string):
    """Parse raw cookie string into dictionary"""
    cookies = {}
    cookie_string = cookie_string.strip().replace('\n', '').replace('\r', '')
    
    for item in cookie_string.split('; '):
        item = item.strip()
        if '=' in item:
            key, value = item.split('=', 1)
            cookies[key.strip()] = value.strip()
    
    return cookies

# ============================================
# URL Parsing
# ============================================

def parse_yelp_url(url):
    """Parse Yelp search URL"""
    try:
        parsed = urlparse(url)
        params = parse_qs(parsed.query)
        
        find_desc = unquote(params.get('find_desc', ['Restaurants'])[0])
        find_loc = unquote(params.get('find_loc', ['New York, NY'])[0])
        find_loc = find_loc.replace('+', ' ')
        
        print(f"\n✓ URL parsed successfully:")
        print(f"  Search keyword: {find_desc}")
        print(f"  Location: {find_loc}")
        
        return find_desc, find_loc
    except Exception as e:
        print(f"❌ Failed to parse URL: {e}")
        return None, None

# ============================================
# Restaurant Crawling
# ============================================

def get_restaurants(find_desc, find_loc, cookie_dict, start=0):
    """Fetch restaurant data from Yelp search snippet API"""
    url = "https://www.yelp.com/search/snippet"
    parent_request_id = uuid.uuid4().hex[:16]
    
    headers = {
        'accept': '*/*',
        'accept-encoding': 'gzip, deflate, br, zstd',
        'accept-language': 'zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6',
        'cache-control': 'no-cache',
        'pragma': 'no-cache',
        'priority': 'u=1, i',
        'referer': f'https://www.yelp.com/search?find_desc={find_desc}&find_loc={find_loc.replace(" ", "+")}&start={start}',
        'sec-ch-device-memory': '8',
        'sec-ch-ua': '"Microsoft Edge";v="143", "Chromium";v="143", "Not A(Brand";v="24"',
        'sec-ch-ua-arch': '"x86"',
        'sec-ch-ua-full-version-list': '"Microsoft Edge";v="143.0.3650.75", "Chromium";v="143.0.7499.41", "Not A(Brand";v="24.0.0.0"',
        'sec-ch-ua-mobile': '?0',
        'sec-ch-ua-model': '""',
        'sec-ch-ua-platform': '"Windows"',
        'sec-fetch-dest': 'empty',
        'sec-fetch-mode': 'cors',
        'sec-fetch-site': 'same-origin',
        'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36 Edg/143.0.0.0'
    }
    
    params = {
        'find_desc': find_desc,
        'find_loc': find_loc,
        'start': start,
        'parent_request_id': parent_request_id,
        'request_origin': 'user'
    }
    
    try:
        if 'curl_cffi' in sys.modules:
            response = requests.get(
                url, params=params, headers=headers,
                cookies=cookie_dict, timeout=30, impersonate="edge101"
            )
        else:
            response = requests.get(
                url, params=params, headers=headers,
                cookies=cookie_dict, timeout=30
            )
        
        if response.status_code == 403:
            print("\n⚠️  403 Forbidden - Cookie may be expired")
            return None
        
        response.raise_for_status()
        return response.json()
    except Exception as e:
        print(f"   ❌ Request failed: {e}")
        return None

def parse_restaurants(data):
    """Parse restaurant list and correctly extract bizId"""
    if not data:
        return []
    
    restaurants = []
    components = data.get('searchPageProps', {}).get('mainContentComponentsListProps', [])
    
    for component in components:
        if component.get('searchResultLayoutType') == 'iaResult' and not component.get('isAd'):
            biz = component.get('searchResultBusiness', {})
            
            restaurant = {
                'biz_id': component.get('bizId', ''),
                'alias': biz.get('alias', ''),
                'ranking': component.get('ranking'),
                'name': biz.get('name'),
                'rating': biz.get('rating'),
                'review_count': biz.get('reviewCount'),
                'price': biz.get('priceRange'),
                'phone': biz.get('phone'),
                'categories': ', '.join([c.get('title', '') for c in biz.get('categories', [])]),
                'neighborhoods': ', '.join(biz.get('neighborhoods', [])),
                'url': 'https://www.yelp.com' + biz.get('businessUrl', ''),
            }
            
            restaurants.append(restaurant)
    
    return restaurants

# ============================================
# Review Crawling
# ============================================

def get_reviews(biz_id, alias, cookie_dict, page_offset=0):
    """Fetch a single page of reviews – using full working headers"""
    url = "https://www.yelp.com/gql/batch"
    
    headers = {
        'accept': '*/*',
        'accept-encoding': 'gzip, deflate, br, zstd',
        'accept-language': 'zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6',
        'cache-control': 'no-cache',
        'content-type': 'application/json',
        'origin': 'https://www.yelp.com',
        'pragma': 'no-cache',
        'priority': 'u=1, i',
        'referer': f'https://www.yelp.com/biz/{alias}',
        'sec-ch-device-memory': '8',
        'sec-ch-ua': '"Microsoft Edge";v="143", "Chromium";v="143", "Not A(Brand";v="24"',
        'sec-ch-ua-arch': '"x86"',
        'sec-ch-ua-full-version-list': '"Microsoft Edge";v="143.0.3650.75", "Chromium";v="143.0.7499.41", "Not A(Brand";v="24.0.0.0"',
        'sec-ch-ua-mobile': '?0',
        'sec-ch-ua-model': '""',
        'sec-ch-ua-platform': '"Windows"',
        'sec-fetch-dest': 'empty',
        'sec-fetch-mode': 'cors',
        'sec-fetch-site': 'same-origin',
        'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36 Edg/143.0.0.0'
    }
    
    cursor_data = json.dumps({"version": 1, "type": "offset", "offset": page_offset})
    after_cursor = base64.b64encode(cursor_data.encode()).decode()
    
    payload = [{
        "operationName": "GetBusinessReviewFeed",
        "variables": {
            "eliteAllStarSourceFlow": "biz_page_review_feed",
            "encBizId": biz_id,
            "reviewsPerPage": 10,
            "selectedReviewEncId": "",
            "hasSelectedReview": False,
            "sortBy": "RELEVANCE_DESC",
            "languageCode": "en",
            "ratings": [5, 4, 3, 2, 1],
            "queryText": "",
            "isSearching": False,
            "after": after_cursor,
            "isTranslating": False,
            "translateLanguageCode": "en",
            "reactionsSourceFlow": "businessPageReviewSection",
            "guv": "8BC7547D87DD9DF2",
            "minConfidenceLevel": "HIGH_CONFIDENCE",
            "highlightType": "",
            "highlightIdentifier": "",
            "isHighlighting": False,
            "shouldFetchAddress": True
        },
        "extensions": {
            "operationType": "query",
            "documentId": "66db1c3377fb0a5ecc4d765d33263be3bd14f178868e0824687e4836c5104ee1"
        }
    }]
    
    try:
        if 'curl_cffi' in sys.modules:
            response = requests.post(
                url, headers=headers, json=payload,
                cookies=cookie_dict, timeout=30, impersonate="edge101"
            )
        else:
            response = requests.post(
                url, headers=headers, json=payload,
                cookies=cookie_dict, timeout=30
            )
        
        response.raise_for_status()
        return response.json()
    except Exception as e:
        return None

def parse_reviews(data):
    """Parse review data"""
    try:
        if not data or 'errors' in data[0]:
            return []
        
        reviews_data = data[0].get("data", {}).get("business", {}).get("reviews", {}).get("edges", [])
        reviews = []
        
        for edge in reviews_data:
            review = edge.get("node", {})
            reviews.append({
                "review_id": review.get("encid", ""),
                "rating": review.get("rating"),
                "text": review.get("text", {}).get("full", ""),
                "language": review.get("text", {}).get("language", ""),
                "author_id": review.get("author", {}).get("encid", ""),
                "author_name": review.get("author", {}).get("markupDisplayName", ""),
            })
        
        return reviews
    except:
        return []

def get_all_reviews(biz_id, alias, cookie_dict, max_reviews):
    """Batch fetch reviews – with detailed logging"""
    all_reviews = []
    max_pages = (max_reviews + 9) // 10
    
    print(f" (target {max_reviews} reviews)")
    
    for page in range(max_pages):
        page_offset = page * 10
        print(f"      → Page {page + 1}/{max_pages} (offset={page_offset})...", end=" ", flush=True)
    
        result = get_reviews(biz_id, alias, cookie_dict, page_offset=page_offset)
        
        if result:
            reviews = parse_reviews(result)
            if reviews:
                all_reviews.extend(reviews)
                print(f"✓ Fetched {len(reviews)} (total {len(all_reviews)})")
                
                if len(all_reviews) >= max_reviews:
                    all_reviews = all_reviews[:max_reviews]
                    print(f"      ✓ Target reached")
                    break
            else:
                print(f"❌ No data")
                break
        else:
            print(f"❌ Request failed")
            break
        
        if page < max_pages - 1 and len(all_reviews) < max_reviews:
            delay = random.uniform(1, 2)
            print(f"      ⏳ Sleeping {delay:.1f}s...", flush=True)
            time.sleep(delay)
    
    return all_reviews

# ============================================
# Export to Excel
# ============================================

def export_to_excel(restaurants, all_reviews_dict, output_file):
    """Export data to Excel – reviews only"""
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment
        from openpyxl.utils import get_column_letter
    except ImportError:
        print("❌ openpyxl required: pip install openpyxl")
        return None
    
    wb = Workbook()
    if 'Sheet' in wb.sheetnames:
        wb.remove(wb['Sheet'])
    
    # Create review sheet only
    ws = wb.create_sheet("Reviews")
    headers = ['Restaurant Name', 'Rating', 'Review Text', 'Author']
    ws.append(headers)
    
    # Header style
    header_fill = PatternFill(start_color='4472C4', end_color='4472C4', fill_type='solid')
    header_font = Font(bold=True, color='FFFFFF', size=11)
    
    for col_num in range(1, len(headers) + 1):
        cell = ws.cell(1, col_num)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal='center', vertical='center')
    
    # Append reviews – one review per row
    if all_reviews_dict:
        for biz_id, data in all_reviews_dict.items():
            restaurant_name = data['restaurant_name']
            for review in data['reviews']:
                ws.append([
                    restaurant_name,
                    review.get('rating', ''),
                    review.get('text', ''),
                    review.get('author_name', '')
                ])
    
    # Set column widths
    column_widths = [30, 8, 100, 20]
    for i, width in enumerate(column_widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = width
    
    # Freeze header row
    ws.freeze_panes = 'A2'
    
    wb.save(output_file)
    print(f"\n✅ Excel file saved: {output_file}")
    return output_file

# ============================================
# Main Function
# ============================================

def main():
    print("=" * 80)
    print("Yelp Full Crawler System – Final Integrated Version")
    print("=" * 80)
    
    # Cookie
    cookie_str = load_cookie_from_file()
    if not cookie_str:
        cookie_str = get_cookie_from_console()
    else:
        use_saved = input("\nUse saved Cookie? (y/n): ").strip().lower()
        if use_saved != 'y':
            cookie_str = get_cookie_from_console()
    
    if not cookie_str:
        print("\n❌ No valid Cookie provided")
        return
    
    cookie_dict = parse_cookies(cookie_str)
    print(f"✓ Cookie parsed successfully ({len(cookie_dict)} fields)\n")
    
    # URL
    print("=" * 80)
    print("Please provide a Yelp search URL")
    print("=" * 80)
    print("\nExample https://www.yelp.com/search?find_desc=Restaurants&find_loc=New+York%2C+NY+10001\n")
    
    search_url = input("Enter URL: ").strip()
    if not search_url:
        print("❌ URL cannot be empty")
        return
    
    find_desc, find_loc = parse_yelp_url(search_url)
    if not find_desc or not find_loc:
        return
    
    # Crawling configuration
    print("\n" + "=" * 80)
    print("Crawling Configuration")
    print("=" * 80)
    
    max_pages = input("\nNumber of search pages (default: 3): ").strip()
    max_pages = int(max_pages) if max_pages.isdigit() else 3
    
    print("\nSelect mode:")
    print("1. Crawl reviews for all restaurants")
    print("2. Manually select restaurants")
    print("3. Restaurant list only")
    
    mode = input("\nSelect (1/2/3, default: 1): ").strip() or "1"
    
    # Search restaurants
    print(f"\n🔍 Starting search...")
    all_restaurants = []
    
    for page in range(max_pages):
        start = page * 10
        print(f"  📄 Page {page + 1}/{max_pages}...", end=" ")
        
        data = get_restaurants(find_desc, find_loc, cookie_dict, start)
        if data:
            restaurants = parse_restaurants(data)
            if restaurants:
                all_restaurants.extend(restaurants)
                print(f"✓ {len(restaurants)} found")
            else:
                print("No data")
                break
        else:
            break
        
        if page < max_pages - 1:
            time.sleep(random.uniform(2, 4))
    
    if not all_restaurants:
        print("\n❌ No restaurants found")
        return
    
    print(f"\n✅ Total restaurants found: {len(all_restaurants)}")
    
    # Validate bizId
    print(f"\n🔍 Validating business IDs...")
    valid_count = sum(1 for r in all_restaurants if r['biz_id'])
    print(f"  Valid bizId: {valid_count}/{len(all_restaurants)}")
    
    # Process reviews
    all_reviews_dict = {}
    
    if mode == "3":
        pass
    elif mode == "1":
        reviews_per = input("\nHow many reviews per restaurant? (default: 20): ").strip()
        reviews_per = int(reviews_per) if reviews_per.isdigit() else 20
        
        print(f"\n📝 Starting review crawl...")
        print(f"{'=' * 80}")
        
        for i, r in enumerate(all_restaurants, 1):
            if not r['biz_id']:
                print(f"  [{i}/{len(all_restaurants)}] {r['name']:40s} ❌ No bizId")
                continue
            
            print(f"  [{i}/{len(all_restaurants)}] {r['name']:40s}", end="")
            reviews = get_all_reviews(r['biz_id'], r['alias'], cookie_dict, reviews_per)
            
            if reviews:
                all_reviews_dict[r['biz_id']] = {'restaurant_name': r['name'], 'reviews': reviews}
                print(f"      ✅ Final count: {len(reviews)} reviews")
            else:
                print(f"      ❌ Failed")
            
            if i < len(all_restaurants):
                time.sleep(random.uniform(1, 2))
    
    elif mode == "2":
        print(f"\n{'=' * 80}")
        for i, r in enumerate(all_restaurants, 1):
            biz_id_status = "✓" if r['biz_id'] else "✗"
            print(f"{i:2d}. [{biz_id_status}] {r['name']:40s} ⭐{r['rating']} ({r['review_count']} reviews)")
        
        selection = input("\nSelect restaurants (e.g. 1,3,5 or all): ").strip()
        selected = all_restaurants if selection.lower() == 'all' else []
        
        if selection.lower() != 'all':
            try:
                indices = [int(x.strip()) - 1 for x in selection.split(',')]
                selected = [all_restaurants[i] for i in indices if 0 <= i < len(all_restaurants)]
            except:
                print("❌ Invalid format")
        
        if selected:
            reviews_per = input(f"\nHow many reviews per restaurant? (default: 50): ").strip()
            reviews_per = int(reviews_per) if reviews_per.isdigit() else 50
            
            print(f"\n📝 Starting crawl...")
            print(f"{'=' * 80}")
            
            for i, r in enumerate(selected, 1):
                if not r['biz_id']:
                    print(f"  [{i}/{len(selected)}] {r['name']:40s} ❌ No bizId")
                    continue
                    
                print(f"  [{i}/{len(selected)}] {r['name']:40s}", end="")
                reviews = get_all_reviews(r['biz_id'], r['alias'], cookie_dict, reviews_per)
                
                if reviews:
                    all_reviews_dict[r['biz_id']] = {'restaurant_name': r['name'], 'reviews': reviews}
                    print(f"      ✅ Final count: {len(reviews)} reviews")
                else:
                    print(f"      ❌ Failed")
                
                if i < len(selected):
                    time.sleep(random.uniform(1, 2))
    
    # Export
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = f"yelp_data_{timestamp}.xlsx"
    export_to_excel(all_restaurants, all_reviews_dict if all_reviews_dict else None, output_file)
    
    # Stats
    print(f"\n📊 Statistics:")
    print(f"  - Restaurants: {len(all_restaurants)}")
    if all_reviews_dict:
        total = sum(len(data['reviews']) for data in all_reviews_dict.values())
        print(f"  - Restaurants with reviews: {len(all_reviews_dict)}")
        print(f"  - Total reviews: {total}")
    
    print(f"\n✅ Done!")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠️ Interrupted")
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()