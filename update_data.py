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
    today_start = tw_now.replace(hour=0, minute=0, second=0, microsecond=0)
    start_cutoff = today_start - timedelta(days=14)
    end_cutoff = tw_now.replace(hour=23, minute=59, second=59, microsecond=999999)

    resp = requests.get(URL, timeout=30)
    resp.raise_for_status()
    data = resp.json()

    matched_all = 0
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

            matched_all += 1

            start_raw = item.get("履約開始日") or ""
            end_raw = item.get("最後交易日") or ""
            dt_start = parse_roc_7(start_raw)
            dt_end = parse_roc_7(end_raw)

            # 1. 履約開始需在近 14 天內且不含未來日
            if dt_start is None or not (start_cutoff <= dt_start <= end_cutoff):
                continue
            # 2. 必須有最後交易日、不能已過期、不能開始日比到期日還晚
            if dt_end is None or dt_end < today_start or dt_start > dt_end:
                continue

            code = str(item.get("權證代號") or "").strip()
            name = str(item.get("權證簡稱") or "").strip()
            w_type_raw = str(item.get("權證類型") or "").strip()
            w_type = "認售" if ("售" in w_type_raw or "售" in name) else "認購"
            strike = (
                item.get("最新履約價格(元)/履約指數")
                or item.get("原始履約價格(元)/履約指數")
                or "-"
            )

            matched_recent.append(
                {
                    "權證代碼": code,
                    "權證名稱": name,
                    "類型": w_type,
                    "履約開始日": fmt_roc(start_raw),
                    "出表日期": fmt_roc(item.get("出表日期")),
                    "最後交易日": fmt_roc(end_raw),
                    "標的商品": target_label,
                    "履約價": str(strike).strip(),
                }
            )

    matched_recent.sort(
        key=lambda x: (x.get("履約開始日", ""), x.get("權證代碼", "")),
        reverse=True,
    )

    period_text = (
        f"{fmt_roc(f'{start_cutoff.year-1911}{start_cutoff.month:02d}{start_cutoff.day:02d}')}"
        f" ~ {fmt_roc(f'{tw_now.year-1911}{tw_now.month:02d}{tw_now.day:02d}')}"
        f"（出表日 {report_date}，全標的原共 {matched_all} 檔）"
    )

    payload = {
        "updated_at": tw_now.strftime("%Y-%m-%d %H:%M:%S"),
        "issue_period": period_text,
        "source": "臺灣證券交易所 OpenAPI (t187ap37_L)",
        "total_matched_all": matched_all,
        "count": len(matched_recent),
        "warrants": matched_recent,
    }

    with open("warrants_data.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    print(f"ALL={matched_all} RECENT={len(matched_recent)}")


if __name__ == "__main__":
    main()
