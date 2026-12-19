import json
from datetime import datetime, timedelta
import requests

URL = "https://openapi.twse.com.tw/v1/opendata/t187ap37_L"

TARGET_KEYWORDS = [
    "0050",
    "元大台灣50",
    "台灣50",
    "00631L",
    "台灣50正2",
    "50正2",
    "00632R",
    "台灣50反1",
    "50反1",
]


def parse_roc_7(val):
    s = "".join(ch for ch in str(val or "") if ch.isdigit())
    if len(s) != 7:
        return None
    y = int(s[:3]) + 1911
    m = int(s[3:5])
    d = int(s[5:7])
    try:
        return datetime(y, m, d)
    except ValueError:
        return None


def fmt_roc(val):
    s = "".join(ch for ch in str(val or "") if ch.isdigit())
    if len(s) != 7:
        return str(val or "-")
    return f"{s[:3]}/{s[3:5]}/{s[5:7]}"


def main():
    resp = requests.get(URL, timeout=25)
    resp.raise_for_status()
    data = resp.json()

    now = datetime.now()
    cutoff = now - timedelta(days=14)

    matched_all = []
    matched_recent = []
    report_date = "-"

    if isinstance(data, list):
        for item in data:
            underlying = str(item.get("標的證券/指數") or "").strip()
            code = str(item.get("權證代號") or "").strip()
            name = str(item.get("權證簡稱") or "").strip()

            if report_date == "-" and item.get("出表日期"):
                report_date = fmt_roc(item.get("出表日期"))

            if not any(k in underlying for k in TARGET_KEYWORDS):
                continue

            w_type = str(item.get("權證類型") or "").strip()
            if "售" in w_type or "售" in name:
                w_type = "認售"
            else:
                w_type = "認購"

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
                "發行日期": fmt_roc(start_raw),
                "上市日期": fmt_roc(item.get("出表日期")),
                "到期日期": fmt_roc(item.get("最後交易日")),
                "標的商品": underlying,
                "履約價": str(strike).strip(),
            }
            matched_all.append(row)

            dt_start = parse_roc_7(start_raw)
            if dt_start and dt_start >= cutoff:
                matched_recent.append(row)

    use_recent = len(matched_recent) > 0
    final_rows = matched_recent if use_recent else matched_all
    period_label = (
        f"履約開始日近14天（出表日 {report_date}）"
        if use_recent
        else f"符合標的全部（出表日 {report_date}，t187ap37_L 無發行日欄位）"
    )

    output = {
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "issue_period": period_label,
        "source": "TWSE OpenAPI t187ap37_L",
        "count": len(final_rows),
        "warrants": final_rows,
    }

    with open("warrants_data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"ALL={len(matched_all)} RECENT={len(matched_recent)} SAVED={len(final_rows)}")


if __name__ == "__main__":
    main()
