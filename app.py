import io
import re
import pandas as pd
import requests
from bs4 import BeautifulSoup
import streamlit as st

st.set_page_config(page_title="新發行權證快篩", page_icon="📈", layout="wide")

SHARE_LINK = "https://share.google/Ki0mv3zFVLJEcHFMH"
TARGET_CODES = ["0050", "00631L", "00632R"]

st.title("📊 新發行權證快篩器")
st.markdown(
    f"🔗 **資料來源**：[點此開啟權證市場重要訊息]({SHARE_LINK})（系統頁因網域/雲端限制未提供直連）"
)

st.info(
    "目前 Streamlit 雲端無法直接抓取券商系統頁[span_9](start_span)[span_9](end_span)。"
    "你可以先點上方連結查看，若要篩選請在下方貼上表格內容或上傳 CSV/TSV。"
)

issue_period = st.text_input("發行期間（可手動填入網頁顯示的期間）", value="")

uploaded_file = st.file_uploader("上傳權證清單檔案（CSV / TSV）", type=["csv", "tsv", "txt"])
pasted_text = st.text_area("或直接貼上複製的權證表格內容", height=160)

df = pd.DataFrame()
if uploaded_file is not None:
    raw = uploaded_file.getvalue().decode("utf-8", errors="ignore")
    sep = "\t" if "\t" in raw.splitlines()[0] else "," if raw else "\t"
    try:
        df = pd.read_csv(io.StringIO(raw), sep=sep)
    except Exception:
        df = pd.DataFrame()
elif pasted_text.strip():
    lines = [ln.strip() for ln in pasted_text.strip().splitlines() if ln.strip()]
    rows = []
    for ln in lines:
        parts = re.split(r"\t+|\s{2,}", ln)
        if len(parts) >= 7:
            rows.append(parts[:8])
    if rows:
        cols = ["權證代碼", "權證名稱", "類型", "發行日期", "上市日期", "到期日期", "標的商品", "履約價"][: len(rows[0])]
        df = pd.DataFrame(rows, columns=cols)

if not df.empty:
    target_col = "標的商品" if "標的商品" in df.columns else df.columns[-2]
    type_col = "類型" if "類型" in df.columns else None

    c1, c2, c3 = st.columns([2, 1, 1])
    with c1:
        selected = st.multiselect(
            "標的商品",
            ["0050元大台灣50", "00631L元大台灣50正2", "00632R元大台灣50反1"],
            default=["0050元大台灣50", "00631L元大台灣50正2", "00632R元大台灣50反1"],
        )
    with c2:
        w_type = st.selectbox("類型", ["全部", "認購", "認售"])
    with c3:
        mode = st.radio("顯示", ["卡片網格", "表格"], horizontal=True)

    codes = [s.split("元")[0].split("大")[0] for s in selected]
    mask = df[target_col].astype(str).str.contains("|".join(codes) if codes else "^$", na=False)
    filtered = df[mask].copy()
    if type_col and w_type != "全部":
        filtered = filtered[filtered[type_col].astype(str).str.contains(w_type, na=False)]

    if issue_period:
        st.caption(f"發行期間：{issue_period}")
    st.subheader(f"符合條件：{len(filtered)} 檔")

    if mode == "卡片網格" and not filtered.empty:
        cols = st.columns(2)
        for i, (_, r) in enumerate(filtered.iterrows()):
            with cols[i % 2]:
                st.markdown(
                    f"**{r.iloc[0]}** {r.iloc[1] if len(r) > 1 else ''}  \n"
                    f"標的：{r[target_col]}  \n"
                    f"類型：{r[type_col] if type_col else '-'}｜履約價：{r.iloc[-1]}"
                )
                st.divider()
    else:
        st.dataframe(filtered, use_container_width=True, hide_index=True)
