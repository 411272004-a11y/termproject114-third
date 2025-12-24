import pytest
from datetime import datetime, timedelta
from package import Package
from tracking import TrackingEvent
from service import STANDARD_SERVICE, EXPRESS_OVERNIGHT


# --- 測試數據 Fixtures ---

@pytest.fixture
def clean_tracking_events():
    """確保每次測試前 TrackingEvent.all_events 列表是空的。"""
    TrackingEvent.all_events.clear()
    return TrackingEvent.all_events


@pytest.fixture
def package_data():
    """提供標準測試包裹所需的基本數據"""
    return dict(
        customer_id="CUST-TEST",
        weight=5.0,  # 5 kg
        dimensions=(30, 30, 30),
        declared_value=1000,
        description="Test Item",
        distance_km=200,  # 200 km
    )


# --- T-500 系列：計費邏輯測試 (1.5.16) ---

def test_t501_standard_base_billing(package_data):
    """
    T-501: 測試標準速遞服務的基礎計費是否正確。
    預期總費用: 235.00
    """
    package_data['service_type'] = STANDARD_SERVICE
    package_data['special_services'] = []

    pkg = Package(**package_data)
    assert pkg.billing_cost == 235.00, "標準服務基礎計費計算錯誤"


def test_t502_express_with_special_fee(package_data):
    """
    T-502: 測試隔夜達服務，包含危險物品附加費。
    預期總費用: 585.00 (150+125+100+10 + 200)
    """
    package_data['service_type'] = EXPRESS_OVERNIGHT
    package_data['special_services'] = ["Dangerous"]

    pkg = Package(**package_data)
    assert pkg.billing_cost == 585.00, "特殊服務附加費計算錯誤"


def test_t503_multi_special_fee_and_unlisted(package_data):
    """
    測試多重附加費: 隔夜達，包含 Fragile (75.0) 和 Dangerous (200.0)。
    預期總費用: 385.0 (基礎) + 75.0 + 200.0 = 660.00
    """
    package_data['service_type'] = EXPRESS_OVERNIGHT
    # 嘗試加入兩個已定義的特殊服務和一個未定義的服務
    package_data['special_services'] = ["Dangerous", "Fragile", "Refrigerated"]

    pkg = Package(**package_data)
    # 檢查是否忽略了未定義的 "Refrigerated" 服務，只計入了 Fragile 和 Dangerous
    assert pkg.billing_cost == 660.00, "多重特殊服務或未列出服務計費計算錯誤"


# --- T-300 系列：追蹤與即時性測試 ---

def test_t301_tracking_event_timestamp(clean_tracking_events):
    """
    T-301: 追蹤事件的時間戳記是否接近即時 (滿足 2.1)。
    """
    tracking_num = "TRACK-TIME-TEST"
    start_time = datetime.now()

    # 模擬記錄追蹤事件
    event = TrackingEvent.log_event(
        tracking_number=tracking_num,
        location="HQ",
        status_description="Processed",
        user_role="Admin"
    )
    end_time = datetime.now()

    # 斷言：檢查記錄的時間戳是否在測試開始和結束的極短時間範圍內 (允許 50 毫秒誤差)
    time_diff = end_time - start_time
    assert time_diff < timedelta(milliseconds=50)
    assert start_time <= event.timestamp <= end_time, "追蹤事件的時間戳記不即時"


def test_t302_get_history_ordering(clean_tracking_events):
    """
    T-302: 歷史追蹤查詢結果是否按照時間順序排序 (1.4.13)。
    """
    tracking_num = "TRACK-HISTORY-ORDER"

    # 記錄事件
    event_1 = TrackingEvent.log_event(tracking_num, "Loc A", "Initial", "CS")
    event_2 = TrackingEvent.log_event(tracking_num, "Loc B", "Sorting", "Warehouse")
    event_3 = TrackingEvent.log_event(tracking_num, "Loc C", "Delivered", "Driver")

    # 為了確保測試的嚴謹性，手動調整 timestamp 以確保順序
    event_1.timestamp = datetime(2025, 1, 1, 10, 0, 0)
    event_2.timestamp = datetime(2025, 1, 1, 11, 0, 0)
    event_3.timestamp = datetime(2025, 1, 1, 12, 0, 0)

    history = TrackingEvent.get_history(tracking_num)

    # 斷言：檢查返回的列表是否嚴格按照 timestamp 順序排列
    assert history[0] == event_1
    assert history[1] == event_2
    assert history[2] == event_3