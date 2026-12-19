import json
from pathlib import Path
import pandas as pd
import streamlit as st

st.set_page_config(page_title="新發行權證快篩器", page_icon="📊", layout="wide")

DATA_PATH = Path("warrants_data.json")


def load_data():
    if not DATA_PATH.exists():
        return {}
    try:
        return json.loads(DATA_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


data = load_data()
warrants = data.get("warrants", [])
df = pd.DataFrame(warrants)

st.title("📊 新發行權證快篩器")

st.info(
    f"📅 發行期間：{data.get('issue_period', '-')}\n\n"
    f"🕒 排程最後更新：{data.get('updated_at', '-')}（來源：{data.get('source', '-')}）\n\n"
    f"🔗 原始參考： [臺灣證券交易所權證專區](https://www.twse.com.tw/zh/products/securities/warrant/mops.html)"
)

if df.empty:
    st.warning("目前資料檔中沒有符合 0050 / 00631L / 00632R 的權證。")
    st.stop()

for col in ["權證代碼", "權證名稱", "類型", "履約開始日", "出表日期", "最後交易日", "標的商品", "履約價"]:
    if col not in df.columns:
        df[col] = "-"

targets = sorted(df["標的商品"].dropna().unique().tolist())
selected_targets = st.multiselect("選擇標的商品", options=targets, default=targets)
selected_type = st.selectbox("權證類型", ["全部 (認購+認售)", "認購", "認售"])
view_mode = st.radio("顯示模式", ["📱 手機卡片網格", "📋 完整表格"], horizontal=True)

filtered = df.copy()
if selected_targets:
    filtered = filtered[filtered["標的商品"].isin(selected_targets)]
else:
    filtered = filtered.iloc[0:0]

if selected_type != "全部 (認購+認售)":
    filtered = filtered[filtered["類型"] == selected_type]

st.success(f"✅ 符合條件共 {len(filtered)} 檔權證（檔案內共 {len(df)} 檔）")

if filtered.empty:
    st.info("沒有找到符合所選條件的權證。")
    st.stop()

if view_mode == "📋 完整表格":
    st.dataframe(filtered, use_container_width=True, hide_index=True)
else:
    cols = st.columns(2)
    for idx, row in filtered.reset_index(drop=True).iterrows():
        is_put = row["類型"] == "認售"
        border_color = "#2e7d32" if is_put else "#c62828"
        badge_bg = "#1b5e20" if is_put else "#8e0000"
        with cols[idx % 2]:
            st.markdown(
                f"""
                <div style="border:1px solid {border_color};border-left:5px solid {border_color};
                            border-radius:10px;padding:12px;margin-bottom:12px;background:#111827;">
                    <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;">
                        <strong>{row['權證代碼']} {row['權證名稱']}</strong>
                        <span style="background:{badge_bg};color:#fff;padding:2px 8px;border-radius:6px;font-size:12px;">
                            {row['類型']}
                        </span>
                    </div>
                    <div style="margin-top:8px;font-size:13px;line-height:1.6;">
                        標的：{row['標的商品']}<br>
                        履約開始：{row['履約開始日']}｜到期：{row['最後交易日']}<br>
                        履約價：{row['履約價']}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
