import json
import re
import time
from datetime import datetime
import requests
from bs4 import BeautifulSoup

# 目標三檔標的
TARGET_CODES = ["0050", "00631L", "00632R"]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
}


def fetch_from_fubon():
    """嘗試從富邦 MoneyDJ 抓取新發行權證"""
    base_url = "https://brokerdj.fbs.com.tw/z/zk/zk7/zk702.djhtm"
    session = requests.Session()
    resp = session.get(base_url, headers=HEADERS, timeout=15)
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
    """備援：若海外主機無法解析富邦網域，自動改抓台灣證券交易所(TWSE)公開權證總表"""
    url = "https://www.twse.com.tw/rwd/zh/warrant/stock?response=json"
    resp = requests.get(url, headers=HEADERS, timeout=20)
    data = resp.json()

    rows = []
    # TWSE 官方資料格式解析
    if "data" in data:
        for item in data["data"]:
            # 依證交所欄位取出權證代碼、名稱、標的等資訊
            code = str(item[0]).strip()
            name = str(item[1]).strip()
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


def main():
    try:
        rows, issue_period, source_name = fetch_from_fubon()
        if not rows:
            raise ValueError("富邦資料為空，切換至證交所備援")
    except Exception as e:
        print(f"切換來源原因: {e}")
        rows, issue_period, source_name = fetch_from_twse()

    # 過濾出指定的三檔標的並去重
    seen = set()
    filtered = []
    for r in rows:
        code = r["權證代碼"]
        if code in seen:
            continue
        if any(t in r["標的商品"] for t in TARGET_CODES):
            seen.add(code)
            filtered.append(r)

    output = {
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "issue_period": issue_period,
        "source": source_name,
        "count": len(filtered),
        "warrants": filtered,
    }

    with open("warrants_data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"成功更新 {len(filtered)} 筆權證資料！來源：{source_name}")


if __name__ == "__main__":
    main()
