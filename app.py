import streamlit as st
import pandas as pd
from datetime import datetime

# --- 核心模組匯入 ---
try:
    from package import Package
    from user import User
    from billing import BillingSystem
    from vehicle import Vehicle
    from warehouse import Warehouse
    from service import STANDARD_SERVICE, EXPRESS_OVERNIGHT
except ImportError as e:
    st.error(f"❌ 匯入失敗: {e}")

# --- 1. 系統初始化 (修正單例模式與模擬資料) ---
if 'db' not in st.session_state:
    try:
        # 初始化一個管理員與司機
        admin_user = User("Admin_Boss", "123", "admin")
        driver_user = User("Jack_Driver", "123", "driver")

        st.session_state.db = {
            'packages': [],
            'users': {
                'admin': admin_user,
                'jack': driver_user,
                'linda': User("Linda_CS", "123", "customer_service")
            },
            # 建立倉庫物件
            'warehouse': Warehouse("WH-001", "台北總轉運站", capacity=10),
            # 建立車輛物件並指派司機
            'vehicle': Vehicle("TRUCK-01", "3.5噸物流車", capacity_kg=200),
            'billing': BillingSystem()
        }
        st.session_state.db['vehicle'].assign_driver(driver_user)
    except Exception as e:
        st.error(f"初始化錯誤: {e}")

db = st.session_state.db

# --- 2. 介面設計 ---
st.set_page_config(page_title="智慧物流管理系統", layout="wide")
st.title("📦 物流倉儲計費 - 全功能整合平台")

with st.sidebar:
    st.header("👤 帳號切換")
    user_key = st.selectbox("登入帳號", list(db['users'].keys()))
    current_user = db['users'][user_key]
    st.success(f"登入中: {current_user.username}\n\n角色: {current_user.role}")

tab_order, tab_delivery, tab_wh, tab_finance = st.tabs(["📑 建立運單", "🚛 司機派送", "🏠 倉儲監控", "💰 財務結算"])

# --- Tab 1: 建立運單 (精準連動 Warehouse & Billing) ---
with tab_order:
    col1, col2 = st.columns([1, 2])
    with col1:
        st.subheader("新增包裹")
        with st.form("pkg_form"):
            weight = st.number_input("重量 (kg)", 0.1, 100.0, 5.0)
            dist = st.slider("配送距離 (km)", 1, 500, 50)
            svc_type = st.radio("服務等級", ["標準速遞", "隔夜快遞"])
            submit = st.form_submit_button("確認下單並入庫")

            if submit:
                try:
                    svc = STANDARD_SERVICE if svc_type == "標準速遞" else EXPRESS_OVERNIGHT
                    # 1. 建立 Package 物件
                    new_pkg = Package(
                        customer_id="CUST-01", weight=weight, dimensions=(20, 20, 20),
                        declared_value=500.0, description="一般貨物", service_type=svc,
                        special_services=[], distance_km=float(dist), created_by=current_user
                    )

                    # 2. 連動 Warehouse (精準對齊: add_package 需要 tracking_number)
                    db['warehouse'].add_package(new_pkg.tracking_number)

                    # 3. 連動 BillingSystem (精準對齊: record_payment API)
                    # 因為我們沒有 Customer 物件，這裡模擬一個簡單的介面對接
                    from collections import namedtuple

                    MockCustomer = namedtuple('MockCustomer', ['customer_id'])
                    mock_cust = MockCustomer(customer_id="CUST-01")

                    BillingSystem.record_payment(mock_cust, new_pkg, "Immediate Payment")

                    # 4. 加入主清單
                    db['packages'].append(new_pkg)
                    st.success(f"✅ 包裹 {new_pkg.tracking_number} 已入庫並完成計費！")
                    st.balloons()
                except Exception as e:
                    st.error(f"建立失敗: {e}")

    with col2:
        st.subheader("所有訂單概覽")
        if db['packages']:
            data = [{"單號": p.tracking_number, "重量": f"{p.weight}kg", "運費": f"${p.billing_cost}"} for p in
                    db['packages']]
            st.table(pd.DataFrame(data))

# --- Tab 2: 司機派送 (連動 Vehicle) ---
with tab_delivery:
    v = db['vehicle']
    st.subheader(f"🚛 車輛狀態: {v.vehicle_id}")
    col_v1, col_v2 = st.columns(2)
    col_v1.metric("當前載重", f"{v.current_load} kg")
    col_v2.metric("剩餘空間", f"{v.capacity_kg - v.current_load} kg")

    st.divider()
    st.write("### 待處理包裹 (點擊即可裝車)")
    # 找出還在倉庫(Warehouse)裡的包裹來裝車
    warehouse_pkgs = db['warehouse'].list_packages()

    for t_num in warehouse_pkgs:
        if st.button(f"📦 將 {t_num} 裝車", key=t_num):
            # 找到對應的 Package 物件
            target_pkg = next((p for p in db['packages'] if p.tracking_number == t_num), None)
            if target_pkg:
                try:
                    # 連動 Vehicle: load_package
                    v.load_package(target_pkg, user=current_user)
                    # 從倉庫移除
                    db['warehouse'].remove_package(t_num)
                    st.success(f"包裹 {t_num} 已裝車！")
                    st.rerun()
                except Exception as e:
                    st.error(f"裝車失敗: {e}")

# --- Tab 3: 倉儲監控 (連動 Warehouse) ---
with tab_wh:
    wh = db['warehouse']
    st.subheader(f"🏠 倉庫地點：{wh.location} ({wh.warehouse_id})")

    # 這裡使用你 warehouse.py 裡的 stored_packages (是一個 set)
    current_count = len(wh.stored_packages)
    st.progress(current_count / wh.capacity)
    st.write(f"📊 庫存使用量：{current_count} / {wh.capacity}")
    st.write(f"🔔 倉庫狀態：{wh.status}")

    if current_count > 0:
        st.write("#### 目前在倉包裹清單：")
        st.write(wh.list_packages())  # 呼叫你寫的 list_packages() 方法

# --- Tab 4: 財務結算 (連動 BillingSystem) ---
with tab_finance:
    st.subheader("💰 財務收支明細 (BillingSystem.all_records)")
    # 直接讀取 BillingSystem 類別變數
    records = BillingSystem.list_all_records()
    if records:
        # 將 BillingRecord 物件轉為 DataFrame 顯示
        billing_data = [{
            "時間": r.timestamp.strftime("%H:%M:%S"),
            "單號": r.tracking_number,
            "金額": r.amount,
            "方式": r.method
        } for r in records]
        st.dataframe(pd.DataFrame(billing_data), use_container_width=True)
    else:
        st.info("目前尚無計費紀錄。")