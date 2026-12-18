import streamlit as st
import pandas as pd
import math
import datetime

st.set_page_config(page_title="マイク料金見積シミュレータ", page_icon="🎤", layout="wide")

st.title("🎤 マイク料金見積シミュレータ")
st.write("会場・宴席情報・利用時間・ご希望のマイク本数を入力すると、最適なプランの概算料金と内訳を算出します。")

# 備考欄などのテーブルセルを折り返さず1行にするCSS
st.markdown("""
<style>
    /* Streamlitのテーブルセル全般で折り返しを禁止し1行表示にする */
    div[data-testid="stTable"] td, div[data-testid="stTable"] th {
        white-space: nowrap !important;
    }
</style>
""", unsafe_allow_html=True)

# データ読み込みおよび会場名の置換マップ定義
NAME_MAPPING = {
    "ボールルーム": "シャングリ・ラボールルーム",
    "コンウェイ1・2・3": "コンウェイルーム（各Ⅰ・Ⅱ・Ⅲ）",
    "コンウェイ2＆3": "コンウェイルーム（Ⅱ&Ⅲ）",
    "コンウェイルーム": "コンウェイルーム（Ⅱ＆Ⅲ）",
    "パビリオン": "ザ・パビリオン"
}

@st.cache_data
def load_data():
    excel_file = 'マイク料金表.xlsx'
    xls = pd.ExcelFile(excel_file)
    data_dict = {}
    for sheet in xls.sheet_names:
        display_name = NAME_MAPPING.get(sheet, sheet)
        df = pd.read_excel(excel_file, sheet_name=sheet)
        df = df.fillna(0)
        data_dict[display_name] = df
    return data_dict

def safe_int(val):
    try:
        return int(float(val))
    except (ValueError, TypeError):
        return 0

try:
    data = load_data()
    venues = list(data.keys())

    # 0. 宴席情報・基本情報の入力
    st.subheader("📝 宴席情報・基本情報")
    col_info1, col_info2 = st.columns(2)
    with col_info1:
        banquet_name = st.text_input("宴席名（手入力）", value="", placeholder="例：〇〇株式会社 様 ご利用")
        staff_name = st.text_input("担当者名（アルファベット手入力）", value="", placeholder="例：Tanaka / John Smith")

    with col_info2:
        event_date = st.date_input("利用日付", value=datetime.date.today())
        
    st.markdown("---")
    
    # 1. 会場選択
    selected_venue = st.selectbox("📍 会場を選択してください", venues, index=0)
    
    df = data[selected_venue]
    
    # デフォルトマイク本数
    first_row = df.iloc[0]
    def get_base_qty(col_keyword):
        col = next((c for c in df.columns if col_keyword in str(c)), None)
        return safe_int(first_row[col]) if col else 0

    default_wired = max(1, get_base_qty("基本有線"))
    default_wireless = get_base_qty("基本ワイヤレス")
    default_pin = get_base_qty("基本ピン")

    st.markdown("---")
    
    # 2. 利用時間選択
    st.subheader("⏰ ご利用時間を指定してください（幹事来館〜終了）")
    
    time_options = []
    for h in range(7, 24):
        time_options.append(f"{h:02d}:00")
        if h < 23:
            time_options.append(f"{h:02d}:30")

    col_t1, col_t2 = st.columns(2)
    with col_t1:
        start_time_str = st.selectbox("幹事来館時間", time_options, index=2, key="start_time")
    with col_t2:
        end_time_str = st.selectbox("終了時間", time_options, index=14, key="end_time")
        
    start_h, start_m = map(int, start_time_str.split(":"))
    end_h, end_m = map(int, end_time_str.split(":"))
    
    start_val = start_h + start_m / 60.0
    end_val = end_h + end_m / 60.0
    
    use_hours = end_val - start_val
    
    if use_hours <= 0:
        st.warning("⚠️ 終了時間は開始時間より後の時間を選択してください。")
        use_hours = 0
        extension_hours = 0
    else:
        st.info(f"💡 利用予定時間: **{use_hours:.1f} 時間**")
        raw_extension_hours = max(0.0, use_hours - 6.0)
        extension_hours = math.ceil(raw_extension_hours)
    
    st.markdown("---")
    
    # 3. マイク本数指定
    st.subheader("🎤 ご希望のマイク本数を指定してください")
    st.caption("※基本料金に含まれるマイク本数も含めた「全体の必要本数」をご指定ください。")
    
    col1, col2, col3 = st.columns(3)
    with col1:
        req_wired = st.number_input("有線マイク (本)", min_value=1, max_value=10, value=safe_int(default_wired), key=f"wired_{selected_venue}")
    with col2:
        req_wireless = st.number_input("ワイヤレスマイク (本)", min_value=0, max_value=10, value=safe_int(default_wireless), key=f"wireless_{selected_venue}")
    with col3:
        req_pin = st.number_input("ピンマイク (本)", min_value=0, max_value=10, value=safe_int(default_pin), key=f"pin_{selected_venue}")
        
    st.markdown("---")
    
    # 検索処理
    wireless_col = next((c for c in df.columns if 'ワイ合計' in str(c)), None)
    pin_col = next((c for c in df.columns if 'ピン合計' in str(c)), None)
    wired_col = next((c for c in df.columns if '有線合計' in str(c)), None)
    if not wired_col:
        wired_col = next((c for c in df.columns if '基本有線' in str(c)), None)
    
    cond = pd.Series([True] * len(df))
    if wireless_col:
        cond = cond & (df[wireless_col].apply(safe_int) == req_wireless)
    if pin_col:
        cond = cond & (df[pin_col].apply(safe_int) == req_pin)
    if wired_col:
        cond = cond & (df[wired_col].apply(safe_int) == req_wired)
        
    matched = df[cond]
    
    st.subheader("💰 見積・内訳結果")
    
    if not matched.empty:
        row = matched.iloc[0]
        raw_total_price = safe_int(row['合計']) if '合計' in row else 0
        
        op_col = next((c for c in df.columns if 'オペレーター' in str(c)), None)
        op_price = safe_int(row[op_col]) if op_col else 0
        
        is_ballroom = ("ボールルーム" in selected_venue)
        base_ext_unit_price = 15000 if is_ballroom else 3000
        base_ext_price = extension_hours * base_ext_unit_price
        
        op_ext_unit_price = 15000
        op_ext_price = extension_hours * op_ext_unit_price if op_price > 0 else 0
        
        # オペレーター料金およびオペレーター延長料金を含めて合計を計算
        calc_total_price = raw_total_price + base_ext_price + op_ext_price
        # 消費税（10%）の計算
        calc_tax_included_price = math.floor(calc_total_price * 1.10)
        
        op_note_str = " (※オペレーター料金・延長料金含む)" if op_price > 0 and extension_hours > 0 else (" (※オペレーター料金含む)" if op_price > 0 else "")
        st.success(f"### **概算合計金額: {calc_total_price:,} 円 (税込: {calc_tax_included_price:,} 円)**{op_note_str}")

        if '連絡' in row and str(row['連絡']).strip() in ['〇', '○', '1']:
            if op_price > 0:
                st.warning("⚠️ この構成は音響オペレーターまたは追加機器の調整が必要です（連絡要）。")
            else:
                st.warning("⚠️ この構成は追加機器の調整が必要です（連絡要）。")
            
        display_banquet_name = banquet_name if banquet_name.strip() else "（未入力）"
        display_staff_name = staff_name if staff_name.strip() else "（未入力）"
        formatted_date = event_date.strftime("%Y年%m月%d日")
        
        st.info(f"📌 **宴席・基本情報**\n\n"
                f"- **宴席名:** {display_banquet_name}\n"
                f"- **担当者名:** {display_staff_name}\n"
                f"- **利用日付:** {formatted_date}\n"
                f"- **会場名:** {selected_venue}\n"
                f"- **ご利用時間:** {start_time_str} 〜 {end_time_str} （{use_hours:.1f}時間）")

        st.write("#### 📋 料金内訳明細")
        
        detail_table = []
        cols = list(df.columns)
        base_price_idx = next((i for i, c in enumerate(cols) if '基本料金' in str(c)), -1)
        
        if base_price_idx != -1:
            base_price = safe_int(row[cols[base_price_idx]])
            if base_price > 0:
                base_info = []
                for idx in range(0, base_price_idx):
                    c_name = str(cols[idx]).split('.')[0]
                    c_qty = safe_int(row[cols[idx]])
                    if '基本' in c_name and c_qty > 0:
                        base_info.append(f"{c_name}:{c_qty}本")
                
                info_str = f"{', '.join(base_info)}込" if base_info else ""
                detail_table.append({
                    "項目名": "基本料金",
                    "備考": f"6時間まで ({info_str})" if info_str else "6時間まで",
                    "数量": "1 式",
                    "単価": f"{base_price:,} 円",
                    "小計": f"{base_price:,} 円"
                })
            
            if extension_hours > 0:
                detail_table.append({
                    "項目名": "会場基本料金 延長",
                    "備考": f"6時間超え分 (繰り上げ算定: {extension_hours}時間)",
                    "数量": f"{extension_hours} 時間",
                    "単価": f"{base_ext_unit_price:,} 円",
                    "小計": f"{base_ext_price:,} 円"
                })
            
            for idx in range(base_price_idx + 1, len(cols)):
                col_name = str(cols[idx])
                clean_name = col_name.split('.')[0]
                
                if clean_name in ['合計', '連絡', 'ワイ合計', 'ピン合計', '有線合計']:
                    continue
                    
                subtotal = safe_int(row[col_name])
                if subtotal > 0:
