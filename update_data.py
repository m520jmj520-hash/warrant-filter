import json
from datetime import datetime
import requests

URL = "https://openapi.twse.com.tw/v1/opendata/t187ap37_L"
TARGET_CODES = ["0050", "00631L", "00632R"]

def main():
    resp = requests.get(URL, timeout=25)
    resp.raise_for_status()
    data = resp.json()

    print("TOTAL:", len(data) if isinstance(data, list) else type(data))
    samples = data[:5] if isinstance(data, list) else []
    if samples:
        print("KEYS:", list(samples[0].keys()))
        print("SAMPLE_0:", samples[0])

    # 先用「整筆轉文字」去搜 0050 / 00631L / 00632R，不限欄位名、也不限日期
    hits = []
    if isinstance(data, list):
        for item in data:
            text = json.dumps(item, ensure_ascii=False)
            if any(code in text for code in TARGET_CODES):
                hits.append(item)

    print("HITS_COUNT:", len(hits))
    if hits:
        print("HIT_0:", hits[0])

    output = {
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "issue_period": "除錯模式（不限日期）",
        "source": "TWSE OpenAPI t187ap37_L (debug)",
        "count": len(hits),
        "hits_preview": hits[:20],
        "keys": list(samples[0].keys()) if samples else [],
        "warrants": [],
    }

    with open("warrants_data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
