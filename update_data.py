import json
import os
import re
import time
from datetime import datetime
import requests
from bs4 import BeautifulSoup

TARGET_CODES = ["0050", "00631L", "00632R"]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Referer": "https://www.twse.com.tw/",
}


def fetch_from_fubon():
    base_url = "https://brokerdj.fbs.com.tw/z/zk/zk7/zk702.djhtm"
    session = requests.Session()
    resp = session.get(base_url, headers=HEADERS, timeout=15)
    resp.raise_for_status()
    resp.encoding = "cp950"
    soup = BeautifulSoup(resp.text, "lxml")
    page_text = soup.get_text()

    period_match = re.search(
        r"發行期間[:：]\s*(\d+/\d+/\d+\s*[~～-]\s*\d+/\d+/\d+)", page_text
    )
    issue_period = period_match.group(1) if period_match else "近期新發行"

    page_match = re.search(r"頁次[:：]\s*\d+\s*/\s*(\d+)", page_text)
    total_pages = min(int(page_match.group(1)), 150) if page_match else 1

    def parse_table(s):
        rows = []
        for tr in s.find_all("tr"):
            tds = [td.get_text(strip=True) for td in tr.find_all("td")]
            if len(tds) == 8 and tds[0].isdigit() and tds[2] in ["認購", "認售"]:
                rows.append(
                    {
                        "權證代碼": tds[0],
                        "權證名稱": tds[1],
                        "類型": tds[2],
                        "發行日期": tds[3],
                        "上市日期": tds[4],
                        "到期日期": tds[5],
                        "標的商品": tds[6],
                        "履約價": tds[7],
                    }
                )
        return rows

    all_rows = parse_table(soup)
    for page in range(2, total_pages + 1):
        try:
            r = session.get(f"{base_url}?C={page}", headers=HEADERS, timeout=10)
            r.encoding = "cp950"
            parsed = parse_table(BeautifulSoup(r.text, "lxml"))
            if parsed and all_rows and parsed[0]["權證代碼"] == all_rows[0]["權證代碼"]:
                r = session.get(f"{base_url}?Page={page}", headers=HEADERS, timeout=10)
                r.encoding = "cp950"
                parsed = parse_table(BeautifulSoup(r.text, "lxml"))
            all_rows.extend(parsed)
            time.sleep(0.05)
        except Exception:
            continue

    return all_rows, issue_period, "富邦證券權證市場重要訊息"


def fetch_from_twse():
    url = "https://www.twse.com.tw/rwd/zh/warrant/stock?response=json"
    resp = requests.get(url, headers=HEADERS, timeout=20)
    print(f"TWSE status={resp.status_code}, preview={resp.text[:200]!r}")
    resp.raise_for_status()

    try:
        data = resp.json()
    except ValueError as exc:
        raise ValueError(f"TWSE 回傳非 JSON: {resp.text[:120]!r}") from exc

    rows = []
    if isinstance(data, dict) and isinstance(data.get("data"), list):
        for item in data["data"]:
            code = str(item[0]).strip() if len(item) > 0 else ""
            name = str(item[1]).strip() if len(item) > 1 else ""
            w_type = "認售" if "售" in name else "認購"
            underlying = str(item[3]).strip() if len(item) > 3 else ""
            issue_date = str(item[4]).strip() if len(item) > 4 else "-"
            list_date = str(item[5]).strip() if len(item) > 5 else "-"
            expire_date = str(item[6]).strip() if len(item) > 6 else "-"
            strike = str(item[7]).strip() if len(item) > 7 else "-"

            rows.append(
                {
                    "權證代碼": code,
                    "權證名稱": name,
                    "類型": w_type,
                    "發行日期": issue_date,
                    "上市日期": list_date,
                    "到期日期": expire_date,
                    "標的商品": underlying,
                    "履約價": strike,
                }
            )

    today_str = datetime.now().strftime("%Y/%m/%d")
    return rows, f"證交所最新公告（截至 {today_str}）", "台灣證券交易所(TWSE)官方備援"


def load_existing_payload():
    if os.path.exists("warrants_data.json"):
        try:
            with open("warrants_data.json", "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return None


def main():
    errors = []
    rows = []
    issue_period = "-"
    source_name = "無可用來源"

    try:
        rows, issue_period, source_name = fetch_from_fubon()
    except Exception as e:
        msg = f"富邦抓取失敗: {e}"
        print(msg)
        errors.append(msg)

    if not rows:
        try:
            rows, issue_period, source_name = fetch_from_twse()
        except Exception as e:
            msg = f"TWSE 抓取失敗: {e}"
            print(msg)
            errors.append(msg)

    seen = set()
    filtered = []
    for r in rows:
        code = r.get("權證代碼", "")
        if not code or code in seen:
            continue
        if any(t in str(r.get("標的商品", "")) for t in TARGET_CODES):
            seen.add(code)
            filtered.append(r)

    previous = load_existing_payload()
    if not filtered and previous and previous.get("warrants"):
        output = previous
        output["last_attempt_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        output["last_errors"] = errors
    else:
        output = {
            "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "issue_period": issue_period,
            "source": source_name,
            "count": len(filtered),
            "errors": errors,
            "warrants": filtered,
        }

    with open("warrants_data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"完成寫檔，共 {len(filtered)} 筆；錯誤數：{len(errors)}")


if __name__ == "__main__":
    main()
