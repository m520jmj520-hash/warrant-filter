import json
from datetime import datetime, timedelta, timezone
import requests

URL = "https://openapi.twse.com.tw/v1/opendata/t187ap37_L"

TARGET_RULES = [
    ("0050", ["0050", "元大台灣50", "台灣50"]),
    ("00631L", ["00631L", "台灣50正2", "50正2"]),
    ("00632R", ["00632R", "台灣50反1", "50反1"]),
]


def parse_roc_7(val):
    digits = "".join(ch for ch in str(val or "") if ch.isdigit())
    if len(digits) != 7:
        return None
    year = int(digits[:3]) + 1911
    month = int(digits[3:5])
    day = int(digits[5:7])
    try:
        return datetime(year, month, day)
    except ValueError:
        return None


def fmt_roc(val):
    digits = "".join(ch for ch in str(val or "") if ch.isdigit())
    if len(digits) != 7:
        return str(val or "-").strip() or "-"
    return f"{digits[:3]}/{digits[3:5]}/{digits[5:7]}"


def detect_target_label(underlying):
    text = str(underlying or "").strip()
    for code, keywords in TARGET_RULES:
        if any(k in text for k in keywords):
            if code == "0050" and ("正2" in text or "反1" in text):
                continue
            return f"{code} {text}" if code not in text else text
    return ""


def main():
    tw_now = datetime.now(timezone(timedelta(hours=8))).replace(tzinfo=None)
    cutoff = tw_now - timedelta(days=14)

    resp = requests.get(URL, timeout=30)
    resp.raise_for_status()
    data = resp.json()

    matched_all = []
    matched_recent = []
    report_date = "-"

    if isinstance(data, list):
        for item in data:
            if report_date == "-" and item.get("出表日期"):
                report_date = fmt_roc(item.get("出表日期"))

            underlying_raw = str(item.get("標的證券/指數") or "").strip()
            target_label = detect_target_label(underlying_raw)
            if not target_label:
                continue

            code = str(item.get("權證代號") or "").strip()
            name = str(item.get("權證簡稱") or "").strip()
            w_type_raw = str(item.get("權證類型") or "").strip()
            w_type = "認售" if ("售" in w_type_raw or "售" in name) else "認購"

            start_raw = item.get("履約開始日") or ""
            strike = (
                item.get("最新履約價格(元)/履約指數")
                or item.get("原始履約價格(元)/履約指數")
                or "-"
            )

            row = {
                "權證代碼": code,
                "權證名稱": name,
                "類型": w_type,
                "履約開始日": fmt_roc(start_raw),
                "出表日期": fmt_roc(item.get("出表日期")),
                "最後交易日": fmt_roc(item.get("最後交易日")),
                "標的商品": target_label,
                "履約價": str(strike).strip(),
            }
            matched_all.append(row)

            dt_start = parse_roc_7(start_raw)
            if dt_start is not None and dt_start >= cutoff:
                matched_recent.append(row)

    has_recent = len(matched_recent) > 0
    rows = matched_recent if has_recent else matched_all
    rows.sort(key=lambda x: (x.get("履約開始日", ""), x.get("權證代碼", "")), reverse=True)

    period_text = (
        f"履約開始日近14天（出表日 {report_date}）"
        if has_recent
        else f"近14天無新履約開始，改顯示符合標的全部（出表日 {report_date}）"
    )

    payload = {
        "updated_at": tw_now.strftime("%Y-%m-%d %H:%M:%S"),
        "issue_period": period_text,
        "source": "臺灣證券交易所 OpenAPI (t187ap37_L)",
        "total_matched_all": len(matched_all),
        "total_matched_recent": len(matched_recent),
        "count": len(rows),
        "warrants": rows,
    }

    with open("warrants_data.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    print(f"ALL={len(matched_all)} RECENT={len(matched_recent)} SAVED={len(rows)}")


if __name__ == "__main__":
    main()
