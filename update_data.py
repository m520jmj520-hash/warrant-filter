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


def parse_any_date(date_str):
    """支援 115/12/07、2026/12/07、1151207、20261207"""
    s = re.sub(r"[^0-9/ -]", "", str(date_str)).strip().replace("-", "/")
    if not s:
        return None

    m = re.match(r"^(\d{2,4})/(\d{1,2})/(\d{1,2})$", s)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    elif re.match(r"^\d{7}$", s):
        y, mo, d = int(s[:3]), int(s[3:5]), int(s[5:7])
    elif re.match(r"^\d{8}$", s):
        y, mo, d = int(s[:4]), int(s[4:6]), int(s[6:8])
    else:
        return None

    if y < 1911:
        y += 1911
    try:
        return datetime(y, mo, d)
    except ValueError:
        return None


def to_roc_str(dt):
    return f"{dt.year - 1911}/{dt.month:02d}/{dt.day:02d}"


def pick_field(item, candidates):
    for k in candidates:
        if k in item and item[k] is not None and str(item[k]).strip() != "":
            return str(item[k]).strip()
    # 忽略空白差異比對
    norm_map = {re.sub(r"\s+", "", str(k)): v for k, v in item.items()}
    for k in candidates:
        nk = re.sub(r"\s+", "", k)
        if nk in norm_map and norm_map[nk] is not None and str(norm_map[nk]).strip() != "":
            return str(norm_map[nk]).strip()
    return ""


def fetch_twse_warrants():
    url = "https://openapi.twse.com.tw/v1/opendata/t187ap37_L"
    now = datetime.now()
    two_weeks_ago = now - timedelta(days=14)
    period_str = f"{to_roc_str(two_weeks_ago)} ~ {to_roc_str(now)}（近14日）"

    rows = []
    errors = []
    source_name = "臺灣證券交易所 OpenAPI 權證基本資料"

    try:
        r = requests.get(url, headers=HEADERS, timeout=25)
        r.raise_for_status()
        data = r.json()
        print(f"OpenAPI count={len(data) if isinstance(data, list) else 'not-list'}")
        if isinstance(data, list) and data:
            print("Sample keys:", list(data[0].keys())[:12])
            for item in data:
                code = pick_field(item, ["權證代號", "認購(售)權證代號", "代號"])
                name = pick_field(item, ["權證簡稱", "認購(售)權證簡稱", "名稱"])
                u_code = pick_field(item, ["標的代號", "標的證券代號", "標的代號/名稱"])
                u_name = pick_field(item, ["標的名稱", "標的證券名稱"])
                underlying = f"{u_code}{u_name}".strip() or u_code or u_name

                w_type = pick_field(item, ["權證類型", "認購售權證"])
                if "售" in w_type or "售" in name:
                    w_type = "認售"
                else:
                    w_type = "認購"

                issue_date = pick_field(item, ["發行日期", "發行日"]) or "-"
                list_date = pick_field(item, ["上市日期", "上市日"]) or "-"
                expire_date = pick_field(item, ["最後交易日", "到期日期", "到期日"]) or "-"
                strike = pick_field(item, ["履約價格", "履約價"]) or "-"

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
        msg = f"OpenAPI 失敗: {e}"
        print(msg)
        errors.append(msg)

    # 先過濾標的
    by_target = []
    seen = set()
    for r in rows:
        code = r.get("權證代碼", "")
        if not code or code in seen:
            continue
        blob = f"{r.get('標的商品', '')} {r.get('權證名稱', '')} {code}"
        if any(t in blob for t in TARGET_CODES):
            seen.add(code)
            by_target.append(r)

    print(f"符合標的(未限日期)共 {len(by_target)} 筆")

    # 再過濾近 14 天
    filtered = []
    for r in by_target:
        dt = parse_any_date(r.get("發行日期", "")) or parse_any_date(r.get("上市日期", ""))
        if dt is None or dt >= two_weeks_ago:
            filtered.append(r)

    print(f"符合標的且近14天共 {len(filtered)} 筆")
    filtered.sort(key=lambda x: x.get("發行日期", ""), reverse=True)
    return filtered, by_target, period_str, source_name, errors


def main():
    filtered, by_target, period_str, source_name, errors = fetch_twse_warrants()

    # 若近 14 天剛好為 0，先保留標的清單方便在介面確認日期，並標註提示
    final_rows = filtered if filtered else by_target
    note = "" if filtered else "（近14天無符合，暫顯示已抓到的標的清單供核對日期）"

    output = {
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "issue_period": period_str + note,
        "source": source_name,
        "count": len(final_rows),
        "errors": errors,
        "warrants": final_rows,
    }

    with open("warrants_data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"寫入完成：{len(final_rows)} 筆")


if __name__ == "__main__":
    main()
