import json
import os
import pandas as pd
import streamlit as st

st.set_page_config(page_title="新發行權證快篩", page_icon="📈", layout="wide")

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
        font-size: 0.92rem;
        line-height: 1.6;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

SHARE_LINK = "https://share.google/Ki0mv3zFVLJEcHFMH"

st.title("📊 新發行權證快篩器")

# 讀取排程產生的 JSON 檔案
if not os.path.exists("warrants_data.json"):
    st.warning("⏳ 尚未產生資料檔！請先到 GitHub 的「Actions」分頁手動執行一次更新排程。")
    st.markdown(f"🔗 **原始網頁連結**：[點此開啟權證市場重要訊息]({SHARE_LINK})")
    st.stop()

with open("warrants_data.json", "r", encoding="utf-8") as f:
    payload = json.load(f)

issue_period = payload.get("issue_period", "-")
updated_at = payload.get("updated_at", "-")
source_name = payload.get("source", "-")
warrants = payload.get("warrants", [])

st.markdown(
    f"""
    <div class="info-box">
        🗓️ <b>發行期間：</b> {issue_period}<br>
        🕒 <b>排程最後更新：</b> {updated_at}（來源：{source_name}）<br>
        🔗 <b>原始網頁連結：</b> <a href="{SHARE_LINK}" target="_blank">點此開啟權證市場重要訊息</a>
    </div>
    """,
    unsafe_allow_html=True,
)

if not warrants:
    st.info("目前資料檔中沒有符合 0050 / 00631L / 00632R 的權證。")
    st.stop()

df = pd.DataFrame(warrants)

# 篩選器
c1, c2, c3 = st.columns([2, 1, 1])
with c1:
    selected_targets = st.multiselect(
        "選擇標的商品",
        options=["0050元大台灣50", "00631L元大台灣50正2", "00632R元大台灣50反1"],
        default=["0050元大台灣50", "00631L元大台灣50正2", "00632R元大台灣50反1"],
    )
with c2:
    warrant_type = st.selectbox("權證類型", ["全部 (認購+認售)", "認購", "認售"])
with c3:
    view_mode = st.radio("顯示模式", ["📱 手機卡片網格", "📋 完整表格"], horizontal=True)

if selected_targets:
    codes = [t.split("元")[0].split("大")[0] for t in selected_targets]
    df_filtered = df[df["標的商品"].astype(str).str.contains("|".join(codes), na=False)]
else:
    df_filtered = df.iloc[0:0]

if warrant_type != "全部 (認購+認售)":
    df_filtered = df_filtered[df_filtered["類型"] == warrant_type]

st.subheader(f"✅ 符合條件共 {len(df_filtered)} 檔權證")

if df_filtered.empty:
    st.info("沒有找到符合所選條件的權證。")
else:
    if view_mode == "📱 手機卡片網格":
        cols = st.columns(2)
        for idx, (_, row) in enumerate(df_filtered.iterrows()):
            is_call = row["類型"] == "認購"
            badge_color = "#FF4B4B" if is_call else "#00C853"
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
                            <span style="font-size:1.05rem; font-weight:bold; color:#FFFFFF;">{row['權證代碼']} {row['權證名稱']}</span>
                            <span style="background-color:{badge_color}; color:white; padding:2px 8px; border-radius:4px; font-size:0.8rem; font-weight:bold;">{row['類型']}</span>
                        </div>
                        <div style="color:#A0AEC0; font-size:0.85rem; margin-top:4px;">
                            標的：<b>{row['標的商品']}</b>
                        </div>
                        <hr style="margin:8px 0; border-color:#2D3748;">
                        <div style="display:flex; justify-content:space-between; font-size:0.85rem; color:#E2E8F0;">
                            <span>履約價：<b style="color:#F6E05E; font-size:0.95rem;">{row['履約價']}</b></span>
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
    else:
        st.dataframe(df_filtered, use_container_width=True, hide_index=True)
