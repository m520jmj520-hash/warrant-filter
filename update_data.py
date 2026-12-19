import json
import os
import re
from datetime import datetime, timedelta
import requests

TARGET_CODES = ["0050", "00631L", "00632R"]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Referer": "https://www.twse.com.tw/zh/products/securities/warrant/mops.html",
}


def parse_roc_or_ad_date(date_str):
    """將民國年 (115/12/07) 或西元年 (2026/12/07) 轉為 datetime 物件以便計算兩週區間"""
    s = str(date_str).strip().replace("-", "/")
    m = re.match(r"^(\d{2,4})/(\d{1,2})/(\d{1,2})$", s)
    if not m:
        return None
    y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if y < 1911:
        y += 1911
    try:
        return datetime(y, mo, d)
    except ValueError:
        return None


def to_roc_str(dt):
    """轉回民國年格式 (例如 115/12/19) 方便閱讀"""
    return f"{dt.year - 1911}/{dt.month:02d}/{dt.day:02d}"


def fetch_twse_warrants():
    """從臺灣證券交易所公開資料抓取權證並篩選近 14 天內新發行"""
    # 證交所全市場權證基本資料與每日報表端點
    endpoints = [
        "https://www.twse.com.tw/rwd/zh/warrant/stock?response=json",
        "https://openapi.twse.com.tw/v1/opendata/t187ap37_L",
    ]

    now = datetime.now()
    two_weeks_ago = now - timedelta(days=14)
    period_str = f"{to_roc_str(two_weeks_ago)} ~ {to_roc_str(now)}（近14日）"

    rows = []
    used_source = ""
    errors = []

    # 優先嘗試 TWSE OpenAPI (JSON 結構固定、極少被擋)
    try:
        r = requests.get(endpoints[1], headers=HEADERS, timeout=20)
        r.raise_for_status()
        data = r.json()
        if isinstance(data, list) and len(data) > 0:
            used_source = "臺灣證券交易所 OpenAPI 權證基本資料"
            for item in data:
                # 兼容常見欄位名稱
                code = str(item.get("權證代號") or item.get("認購(售)權證代號") or "").strip()
                name = str(item.get("權證簡稱") or item.get("認購(售)權證簡稱") or "").strip()
                underlying_code = str(item.get("標的代號") or item.get("標的證券代號") or "").strip()
                underlying_name = str(item.get("標的名稱") or item.get("標的證券名稱") or "").strip()
                underlying = f"{underlying_code}{underlying_name}".strip()

                w_type = str(item.get("權證類型") or "").strip()
                if not w_type:
                    w_type = "認售" if "售" in name else "認購"

                issue_date = str(item.get("發行日期") or item.get("發 行 日 期") or "-").strip()
                list_date = str(item.get("上市日期") or item.get("上 市 日 期") or "-").strip()
                expire_date = str(item.get("最後交易日") or item.get("到期日期") or "-").strip()
                strike = str(item.get("履約價格") or item.get("履約價") or "-").strip()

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
    except Exception as e:
        errors.append(f"OpenAPI 嘗試失敗: {e}")

    # 若第一組沒抓到，改試 RWD 端點
    if not rows:
        try:
            r = requests.get(endpoints[0], headers=HEADERS, timeout=20)
            r.raise_for_status()
            data = r.json()
            if isinstance(data, dict) and isinstance(data.get("data"), list):
                used_source = "臺灣證券交易所(TWSE)權證資訊"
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
        except Exception as e:
            errors.append(f"RWD 嘗試失敗: {e}")

    # 過濾：1. 指定標的 (0050, 00631L, 00632R)  2. 發行或上市日期在最近 14 天內
    seen = set()
    filtered = []
    for r in rows:
        code = r.get("權證代碼", "")
        if not code or code in seen:
            continue
        if not any(t in r.get("標的商品", "") for t in TARGET_CODES):
            continue

        dt_issue = parse_roc_or_ad_date(r.get("發行日期", ""))
        dt_list = parse_roc_or_ad_date(r.get("上市日期", ""))
        target_dt = dt_issue or dt_list

        # 只保留最近 14 天內發行/上市的權證（若日期無法解析則保留以免漏抓）
        if target_dt is not None and target_dt < two_weeks_ago:
            continue

        seen.add(code)
        filtered.append(r)

    # 依發行日期由新到舊排序
    filtered.sort(key=lambda x: x.get("發行日期", ""), reverse=True)
    return filtered, period_str, (used_source or "無可用來源"), errors


def load_existing_payload():
    if os.path.exists("warrants_data.json"):
        try:
            with open("warrants_data.json", "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return None


def main():
    filtered, period_str, source_name, errors = fetch_twse_warrants()
    previous = load_existing_payload()

    if not filtered and previous and previous.get("warrants"):
        output = previous
        output["last_attempt_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        output["last_errors"] = errors
    else:
        output = {
            "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "issue_period": period_str,
            "source": source_name,
            "count": len(filtered),
            "errors": errors,
            "warrants": filtered,
        }

    with open("warrants_data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"完成寫檔，共 {len(filtered)} 筆近兩週新發行權證；來源：{source_name}")


if __name__ == "__main__":
    main()
