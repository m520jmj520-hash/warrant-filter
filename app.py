import re
import time
import pandas as pd
import requests
from bs4 import BeautifulSoup
import streamlit as st

# --- 1. 網頁基本設定 (針對手機體驗優化) ---
st.set_page_config(page_title="新發行權證快篩", page_icon="📈", layout="wide")

# 自訂 CSS 讓手機上的表格與卡片更好看、不擁擠
st.markdown(
    """
    <style>
    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2rem;
        padding-left: 1rem;
        padding-right: 1rem;
    }
    .info-box {
        background-color: #1E2530;
        border-left: 4px solid #4DA6FF;
        padding: 12px 15px;
        border-radius: 6px;
        margin-bottom: 16px;
        font-size: 0.95rem;
    }
    </style>
""",
    unsafe_allow_html=True,
)

# --- 2. 目標設定 ---
# 原始資料來源 (富邦證券 MoneyDJ 新發行權證系統)
BASE_URL = "https://brokerdj.fbs.com.tw/z/zk/zk7/zk702.djhtm"
SHARE_LINK = "https://share.google/Ki0mv3zFVLJEcHFMH"

# 你指定的三檔標的
TARGET_UNDERLYINGS = ["0050", "00631L", "00632R"]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Referer": "https://brokerdj.fbs.com.tw/",
}


# --- 3. 爬蟲核心函數 (快取 30 分鐘避免重複頻繁請求) ---
@st.cache_data(ttl=1800, show_spinner=False)
def fetch_all_warrants(max_pages_limit=150):
    session = requests.Session()
    all_rows = []
    issue_period = "未偵測到發行期間"
    total_pages = 1

    # 先抓取第 1 頁以取得「發行期間」與「總頁數」
    try:
        resp = session.get(BASE_URL, headers=HEADERS, timeout=15)
        resp.encoding = "cp950"  # 台灣券商網頁標準編碼
        soup = BeautifulSoup(resp.text, "lxml")
    except Exception as e:
        return pd.DataFrame(), f"連線失敗: {e}", 0

    page_text = soup.get_text()

    # 擷取網頁右上角的「發行期間:115/12/05~115/12/19」
    period_match = re.search(
        r"發行期間[:：]\s*(\d+/\d+/\d+\s*[~～-]\s*\d+/\d+/\d+)", page_text
    )
    if period_match:
        issue_period = period_match.group(1)

    # 擷取總頁數 (例如 "頁次：1/142")
    page_match = re.search(r"頁次[:：]\s*\d+\s*/\s*(\d+)", page_text)
    if page_match:
        total_pages = min(int(page_match.group(1)), max_pages_limit)

    # 解析表格的輔助函數
    def parse_table(current_soup):
        rows_data = []
        for tr in current_soup.find_all("tr"):
            tds = [td.get_text(strip=True) for td in tr.find_all("td")]
            # 根據截圖，完整資料列有 8 個欄位：
            # [權證代碼, 權證名稱, 類型, 發行日期, 上市日期, 到期日期, 標的商品, 履約價]
            if (
                len(tds) == 8
                and tds[0].isdigit()
                and tds[2] in ["認購", "認售"]
            ):
                rows_data.append(tds)
        return rows_data

    # 解析第 1 頁
    all_rows.extend(parse_table(soup))

    # 進度條顯示
    progress_bar = st.progress(0, text=f"正在掃描第 1 / {total_pages} 頁...")

    # 依序抓取第 2 頁到最後一頁 (MoneyDJ 分頁參數為 ?C=頁碼 或 ?D=頁碼，依實際網域參數自動嘗試)
    for page in range(2, total_pages + 1):
        try:
            # MoneyDJ zk702 常見分頁參數為 C 或 Page
            r = session.get(
                f"{BASE_URL}?C={page}", headers=HEADERS, timeout=10
            )
            r.encoding = "cp950"
            s = BeautifulSoup(r.text, "lxml")
            parsed = parse_table(s)

            # 若 ?C= 無效 (抓到跟第1頁一樣的內容)，改用 ?Page=
            if parsed and all_rows and parsed[0][0] == all_rows[0][0]:
                r = session.get(
                    f"{BASE_URL}?Page={page}", headers=HEADERS, timeout=10
                )
                r.encoding = "cp950"
                s = BeautifulSoup(r.text, "lxml")
                parsed = parse_table(s)

            all_rows.extend(parsed)
        except Exception:
            pass  # 單頁超時則跳過繼續

        if page % 5 == 0 or page == total_pages:
            progress_bar.progress(
                page / total_pages,
                text=f"正在掃描第 {page} / {total_pages} 頁...",
            )
        time.sleep(0.05)  # 禮貌性微幅延遲，避免被伺服器封鎖

    progress_bar.empty()

    columns = [
        "權證代碼",
        "權證名稱",
        "類型",
        "發行日期",
        "上市日期",
        "到期日期",
        "標的商品",
        "履約價",
    ]
    df = pd.DataFrame(all_rows, columns=columns)

    # 去除可能的重複列並轉換履約價為數值方便排序
    if not df.empty:
        df = df.drop_duplicates(subset=["權證代碼"])
        df["履約價"] = pd.to_numeric(
            df["履約價"].str.replace(",", ""), errors="coerce"
        )

    return df, issue_period, total_pages


# --- 4. 介面呈現 ---
st.title("📊 新發行權證快篩器")

# 執行資料抓取
with st.spinner("連線至權證市場重要訊息中..."):
    df_all, issue_period, total_pages = fetch_all_warrants()

# 頂部資訊欄：顯示發行期間、資料來源連結與更新按鈕
col_info, col_btn = st.columns([4, 1])
with col_info:
    st.markdown(
        f"""
    <div class="info-box">
        🗓️ <b>網站搜尋發行期間：</b> {issue_period} （共掃描 {total_pages} 頁）<br>
        🔗 <b>原始網頁連結：</b> <a href="{SHARE_LINK}" target="_blank">點此開啟權證市場重要訊息</a> ｜ <a href="{BASE_URL}" target="_blank">直連系統頁</a>
    </div>
    """,
        unsafe_allow_html=True,
    )

with col_btn:
    if st.button("🔄 重新抓取最新資料", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

# --- 5. 篩選控制區 (預設鎖定你要的 3 檔標的) ---
if df_all.empty:
    st.error(
        "目前無法取得資料，可能是目標網站暫時無法連線或分頁結構調整。請點擊上方連結確認原網站狀態。"
    )
else:
    # 篩選出包含 0050, 00631L, 00632R 的資料
    pattern = "|".join(TARGET_UNDERLYINGS)
    df_target = df_all[
        df_all["標的商品"].str.contains(pattern, na=False)
    ].copy()

    # 手機版好操作的篩選器
    c1, c2, c3 = st.columns([2, 1, 1])
    with c1:
        selected_targets = st.multiselect(
            "選擇標的商品",
            options=[
                "0050元大台灣50",
                "00631L元大台灣50正2",
                "00632R元大台灣50反1",
            ],
            default=[
                "0050元大台灣50",
                "00631L元大台灣50正2",
                "00632R元大台灣50反1",
            ],
        )
    with c2:
        warrant_type = st.selectbox("權證類型", ["全部 (認購+認售)", "認購", "認售"])
    with c3:
        view_mode = st.radio(
            "顯示模式", ["📱 手機卡片網格", "📋 完整表格"], horizontal=True
        )

    # 套用條件過濾
    if selected_targets:
        # 擷取代號前綴 (0050, 00631L, 00632R) 進行比對，避免名稱微調漏抓
        codes = [t.split("元")[0].split("大")[0] for t in selected_targets]
        df_filtered = df_target[
            df_target["標的商品"].str.contains("|".join(codes), na=False)
        ]
    else:
        df_filtered = df_target.iloc[0:0]

    if warrant_type != "全部 (認購+認售)":
        df_filtered = df_filtered[df_filtered["類型"] == warrant_type]

    st.subheader(f"✅ 符合條件共 {len(df_filtered)} 檔權證")

    if df_filtered.empty:
        st.info("在此發行期間內，沒有找到符合所選條件的權證。")
    else:
        # 模式 A：手機卡片網格 (雙欄並排，免左右滑動，一目了然)
        if view_mode == "📱 手機卡片網格":
            cols = st.columns(2)  # 手機直向或橫向自動調整為清爽網格
            for idx, (_, row) in enumerate(df_filtered.iterrows()):
                is_call = row["類型"] == "認購"
                badge_color = "#FF4B4B" if is_call else "#00C853"  # 台股習慣：紅買(認購)綠賣(認售)
                border_color = "#FF4B4B" if is_call else "#00C853"

                with cols[idx % 2]:
                    st.markdown(
                        f"""
                    <div style="
                        border: 1px solid #333;
                        border-top: 4px solid {border_color};
                        border-radius: 10px;
                        padding: 12px;
                        margin-bottom: 12px;
                        background-color: #161B22;
                    ">
                        <div style="display:flex; justify-content:space-between; align-items:center;">
                            <span style="font-size:1.1rem; font-weight:bold; color:#FFFFFF;">{row['權證代碼']} {row['權證名稱']}</span>
                            <span style="background-color:{badge_color}; color:white; padding:2px 8px; border-radius:4px; font-size:0.8rem; font-weight:bold;">{row['類型']}</span>
                        </div>
                        <div style="color:#A0AEC0; font-size:0.85rem; margin-top:4px;">
                            標的：<b>{row['標的商品']}</b>
                        </div>
                        <hr style="margin:8px 0; border-color:#2D3748;">
                        <div style="display:flex; justify-content:space-between; font-size:0.85rem; color:#E2E8F0;">
                            <span>履約價：<b style="color:#F6E05E; font-size:0.95rem;">{row['履約價']:,.2f}</b></span>
                            <span>發行：{row['發行日期']}</span>
                        </div>
                        <div style="display:flex; justify-content:space-between; font-size:0.8rem; color:#A0AEC0; margin-top:4px;">
                            <span>上市：{row['上市日期']}</span>
                            <span>到期：{row['到期日期']}</span>
                        </div>
                    </div>
                    """,
                        unsafe_allow_html=True,
                    )

        # 模式 B：美化互動表格 (支援點擊欄位標題排序、搜尋)
        else:
            st.dataframe(
                df_filtered,
                use_container_width=True,
                hide_index=True,
                column_config={
                    "權證代碼": st.column_config.TextColumn(
                        "代碼", width="small"
                    ),
                    "權證名稱": st.column_config.TextColumn(
                        "權證名稱", width="medium"
                    ),
                    "類型": st.column_config.TextColumn("類型", width="small"),
                    "履約價": st.column_config.NumberColumn(
                        "履約價", format="%.2f"
                    ),
                    "發行日期": st.column_config.TextColumn(
                        "發行日", width="small"
                    ),
                    "上市日期": st.column_config.TextColumn(
                        "上市日", width="small"
                    ),
                    "到期日期": st.column_config.TextColumn(
                        "到期日", width="small"
                    ),
                    "標的商品": st.column_config.TextColumn(
                        "標的商品", width="medium"
                    ),
                },
            )
