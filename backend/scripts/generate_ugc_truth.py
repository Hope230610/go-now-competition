"""Generate UGC truth set entries for extraction accuracy validation.

Usage:
    python -m scripts.generate_ugc_truth

Generates 50 entries across 6 categories with realistic review data.
"""

from __future__ import annotations

import json
from pathlib import Path

_ENTRIES_DIR = Path(__file__).parent.parent / "app" / "validation" / "ugc_truth" / "entries"

_ENTRIES = [
    # cafe entries (10)
    {"poi_id": "cafe-001", "poi_name": "安静角落咖啡", "poi_category": "cafe",
     "reviews": ["环境很安静，适合一个人看书", "人不多，音乐轻柔", "咖啡不错，座位间距大", "适合发呆的好地方"],
     "ground_truth": {"quiet_score": 0.85, "crowd_score": 0.25, "wait_risk": 0.15, "solo_friendly": 0.90, "date_friendly": 0.50, "recovery_value": 0.80}},
    {"poi_id": "cafe-002", "poi_name": "街角拿铁", "poi_category": "cafe",
     "reviews": ["周末人比较多", "拿铁很好喝", "装修温馨", "适合朋友聊天", "有时候要排队等位"],
     "ground_truth": {"quiet_score": 0.40, "crowd_score": 0.65, "wait_risk": 0.55, "solo_friendly": 0.50, "date_friendly": 0.60, "recovery_value": 0.55}},
    {"poi_id": "cafe-003", "poi_name": "24小时书咖", "poi_category": "cafe",
     "reviews": ["深夜也能来，很安静", "可以看书可以喝咖啡", "一个人来完全没压力", "灯光柔和不刺眼"],
     "ground_truth": {"quiet_score": 0.90, "crowd_score": 0.15, "wait_risk": 0.05, "solo_friendly": 0.95, "date_friendly": 0.30, "recovery_value": 0.85}},
    {"poi_id": "cafe-004", "poi_name": "网红打卡咖啡馆", "poi_category": "cafe",
     "reviews": ["拍照好看但人太多了", "等了半小时才有位子", "饮品颜值高但味道一般", "适合拍照不适合久坐"],
     "ground_truth": {"quiet_score": 0.15, "crowd_score": 0.90, "wait_risk": 0.85, "solo_friendly": 0.30, "date_friendly": 0.55, "recovery_value": 0.20}},
    {"poi_id": "cafe-005", "poi_name": "老树咖啡", "poi_category": "cafe",
     "reviews": ["老店了，环境很舒服", "适合静静坐一下午", "老板人很好", "手冲咖啡很专业"],
     "ground_truth": {"quiet_score": 0.80, "crowd_score": 0.30, "wait_risk": 0.20, "solo_friendly": 0.85, "date_friendly": 0.45, "recovery_value": 0.75}},
    {"poi_id": "cafe-006", "poi_name": "猫咪咖啡馆", "poi_category": "cafe",
     "reviews": ["猫咪很治愈", "适合一个人来撸猫", "有点吵因为猫会跑来跑去", "周末人很多要预约"],
     "ground_truth": {"quiet_score": 0.35, "crowd_score": 0.60, "wait_risk": 0.50, "solo_friendly": 0.80, "date_friendly": 0.55, "recovery_value": 0.70}},
    {"poi_id": "cafe-007", "poi_name": "江景咖啡厅", "poi_category": "cafe",
     "reviews": ["可以看到江景，很放松", "适合约会", "价格偏高", "下午人比较少"],
     "ground_truth": {"quiet_score": 0.60, "crowd_score": 0.45, "wait_risk": 0.35, "solo_friendly": 0.55, "date_friendly": 0.85, "recovery_value": 0.65}},
    {"poi_id": "cafe-008", "poi_name": "社区小咖啡", "poi_category": "cafe",
     "reviews": ["就在小区楼下很方便", "很安静，邻居常来", "价格实惠", "适合每天来坐坐"],
     "ground_truth": {"quiet_score": 0.75, "crowd_score": 0.20, "wait_risk": 0.10, "solo_friendly": 0.85, "date_friendly": 0.35, "recovery_value": 0.70}},
    {"poi_id": "cafe-009", "poi_name": "工业风咖啡", "poi_category": "cafe",
     "reviews": ["装修很有格调", "拍照好看", "音乐声音有点大", "适合年轻人"],
     "ground_truth": {"quiet_score": 0.30, "crowd_score": 0.55, "wait_risk": 0.40, "solo_friendly": 0.50, "date_friendly": 0.65, "recovery_value": 0.45}},
    {"poi_id": "cafe-010", "poi_name": "森林咖啡", "poi_category": "cafe",
     "reviews": ["被绿植包围的感觉很好", "空气清新", "很安静很有自然感", "适合冥想和放松"],
     "ground_truth": {"quiet_score": 0.85, "crowd_score": 0.25, "wait_risk": 0.20, "solo_friendly": 0.80, "date_friendly": 0.55, "recovery_value": 0.90}},

    # park entries (10)
    {"poi_id": "park-001", "poi_name": "莲花山公园", "poi_category": "park",
     "reviews": ["可以看深圳全景", "适合散步和发呆", "周末人多", "绿化很好空气清新"],
     "ground_truth": {"quiet_score": 0.55, "crowd_score": 0.60, "wait_risk": 0.10, "solo_friendly": 0.75, "date_friendly": 0.65, "recovery_value": 0.70}},
    {"poi_id": "park-002", "poi_name": "深圳湾公园", "poi_category": "park",
     "reviews": ["海风很舒服", "日落特别美", "骑车的人多", "适合跑步和散步"],
     "ground_truth": {"quiet_score": 0.50, "crowd_score": 0.55, "wait_risk": 0.05, "solo_friendly": 0.70, "date_friendly": 0.75, "recovery_value": 0.75}},
    {"poi_id": "park-003", "poi_name": "园博园", "poi_category": "park",
     "reviews": ["人少清净", "各种主题花园", "拍照很美", "适合一个人走走"],
     "ground_truth": {"quiet_score": 0.80, "crowd_score": 0.30, "wait_risk": 0.05, "solo_friendly": 0.85, "date_friendly": 0.60, "recovery_value": 0.80}},
    {"poi_id": "park-004", "poi_name": "中心公园", "poi_category": "park",
     "reviews": ["市中心难得的大公园", "跑步的人多", "有大草坪可以躺", "周末比较热闹"],
     "ground_truth": {"quiet_score": 0.45, "crowd_score": 0.60, "wait_risk": 0.05, "solo_friendly": 0.70, "date_friendly": 0.55, "recovery_value": 0.60}},
    {"poi_id": "park-005", "poi_name": "笔架山公园", "poi_category": "park",
     "reviews": ["爬山不算太累", "山顶视野好", "人不算多", "适合周末休闲"],
     "ground_truth": {"quiet_score": 0.65, "crowd_score": 0.40, "wait_risk": 0.05, "solo_friendly": 0.75, "date_friendly": 0.50, "recovery_value": 0.70}},
    {"poi_id": "park-006", "poi_name": "荔枝公园", "poi_category": "park",
     "reviews": ["老公园了，树很大", "早上很多人晨练", "湖边坐着很舒服", "适合发呆"],
     "ground_truth": {"quiet_score": 0.60, "crowd_score": 0.50, "wait_risk": 0.05, "solo_friendly": 0.80, "date_friendly": 0.50, "recovery_value": 0.70}},
    {"poi_id": "park-007", "poi_name": "大沙河公园", "poi_category": "park",
     "reviews": ["沿河步道很舒服", "傍晚人不多", "可以看夕阳", "很安静"],
     "ground_truth": {"quiet_score": 0.75, "crowd_score": 0.30, "wait_risk": 0.05, "solo_friendly": 0.80, "date_friendly": 0.60, "recovery_value": 0.75}},
    {"poi_id": "park-008", "poi_name": "人才公园", "poi_category": "park",
     "reviews": ["夜景很美", "适合散步", "晚上人比较多", "灯光很漂亮"],
     "ground_truth": {"quiet_score": 0.45, "crowd_score": 0.55, "wait_risk": 0.05, "solo_friendly": 0.65, "date_friendly": 0.70, "recovery_value": 0.60}},
    {"poi_id": "park-009", "poi_name": "香蜜公园", "poi_category": "park",
     "reviews": ["花海很美", "人少清净", "适合冥想", "空气非常好"],
     "ground_truth": {"quiet_score": 0.85, "crowd_score": 0.20, "wait_risk": 0.05, "solo_friendly": 0.85, "date_friendly": 0.60, "recovery_value": 0.85}},
    {"poi_id": "park-010", "poi_name": "东湖公园", "poi_category": "park",
     "reviews": ["很大可以走很久", "湖边发呆很好", "周末有花展", "散步路线多"],
     "ground_truth": {"quiet_score": 0.65, "crowd_score": 0.45, "wait_risk": 0.10, "solo_friendly": 0.75, "date_friendly": 0.55, "recovery_value": 0.70}},

    # restaurant entries (10)
    {"poi_id": "rest-001", "poi_name": "安静日料", "poi_category": "restaurant",
     "reviews": ["环境很好很安静", "适合一个人吃饭", "寿司新鲜", "服务态度好"],
     "ground_truth": {"quiet_score": 0.80, "crowd_score": 0.30, "wait_risk": 0.30, "solo_friendly": 0.85, "date_friendly": 0.65, "recovery_value": 0.65}},
    {"poi_id": "rest-002", "poi_name": "热闹火锅店", "poi_category": "restaurant",
     "reviews": ["每次都要排长队", "味道确实好", "很热闹很吵", "适合朋友聚餐"],
     "ground_truth": {"quiet_score": 0.10, "crowd_score": 0.90, "wait_risk": 0.90, "solo_friendly": 0.20, "date_friendly": 0.40, "recovery_value": 0.30}},
    {"poi_id": "rest-003", "poi_name": "河边小酒馆", "poi_category": "restaurant",
     "reviews": ["氛围很浪漫", "适合约会", "鸡尾酒好喝", "晚上有驻唱"],
     "ground_truth": {"quiet_score": 0.45, "crowd_score": 0.50, "wait_risk": 0.35, "solo_friendly": 0.40, "date_friendly": 0.90, "recovery_value": 0.60}},
    {"poi_id": "rest-004", "poi_name": "家常菜馆", "poi_category": "restaurant",
     "reviews": ["妈妈的味道", "分量足价格实惠", "人多但不吵", "每天都想来"],
     "ground_truth": {"quiet_score": 0.55, "crowd_score": 0.55, "wait_risk": 0.40, "solo_friendly": 0.60, "date_friendly": 0.35, "recovery_value": 0.55}},
    {"poi_id": "rest-005", "poi_name": "天台烧烤", "poi_category": "restaurant",
     "reviews": ["可以看到夜景", "适合聚餐", "夏天有点热", "啤酒不错"],
     "ground_truth": {"quiet_score": 0.35, "crowd_score": 0.60, "wait_risk": 0.30, "solo_friendly": 0.30, "date_friendly": 0.50, "recovery_value": 0.45}},
    {"poi_id": "rest-006", "poi_name": "素菜馆", "poi_category": "restaurant",
     "reviews": ["环境清幽", "菜品精致", "适合养生", "人少很安静"],
     "ground_truth": {"quiet_score": 0.85, "crowd_score": 0.20, "wait_risk": 0.15, "solo_friendly": 0.75, "date_friendly": 0.50, "recovery_value": 0.75}},
    {"poi_id": "rest-007", "poi_name": "米其林餐厅", "poi_category": "restaurant",
     "reviews": ["环境高雅", "菜品精致但贵", "需要提前预约", "适合特殊场合"],
     "ground_truth": {"quiet_score": 0.75, "crowd_score": 0.35, "wait_risk": 0.60, "solo_friendly": 0.40, "date_friendly": 0.90, "recovery_value": 0.55}},
    {"poi_id": "rest-008", "poi_name": "深夜食堂", "poi_category": "restaurant",
     "reviews": ["深夜还有得吃", "老板很温暖", "一个人吃也不尴尬", "拉面很好吃"],
     "ground_truth": {"quiet_score": 0.70, "crowd_score": 0.25, "wait_risk": 0.20, "solo_friendly": 0.90, "date_friendly": 0.35, "recovery_value": 0.75}},
    {"poi_id": "rest-009", "poi_name": "网红奶茶店", "poi_category": "restaurant",
     "reviews": ["排队排了40分钟", "味道一般", "包装好看", "不会再来了"],
     "ground_truth": {"quiet_score": 0.20, "crowd_score": 0.85, "wait_risk": 0.90, "solo_friendly": 0.30, "date_friendly": 0.35, "recovery_value": 0.15}},
    {"poi_id": "rest-010", "poi_name": "私房菜", "poi_category": "restaurant",
     "reviews": ["很有家的感觉", "菜品有特色", "位置不好找", "适合小聚"],
     "ground_truth": {"quiet_score": 0.70, "crowd_score": 0.30, "wait_risk": 0.25, "solo_friendly": 0.50, "date_friendly": 0.70, "recovery_value": 0.65}},

    # bookstore entries (7)
    {"poi_id": "book-001", "poi_name": "西西弗书店", "poi_category": "bookstore",
     "reviews": ["书很多很安静", "可以坐一下午", "有咖啡区", "适合一个人来"],
     "ground_truth": {"quiet_score": 0.80, "crowd_score": 0.35, "wait_risk": 0.10, "solo_friendly": 0.90, "date_friendly": 0.40, "recovery_value": 0.80}},
    {"poi_id": "book-002", "poi_name": "旧书店", "poi_category": "bookstore",
     "reviews": ["淘旧书很有意思", "老板很懂书", "人很少很安静", "有种穿越时空的感觉"],
     "ground_truth": {"quiet_score": 0.90, "crowd_score": 0.10, "wait_risk": 0.05, "solo_friendly": 0.90, "date_friendly": 0.30, "recovery_value": 0.80}},
    {"poi_id": "book-003", "poi_name": "24小时书店", "poi_category": "bookstore",
     "reviews": ["深夜也可以来看书", "氛围很好", "适合失眠的夜晚", "灯光柔和"],
     "ground_truth": {"quiet_score": 0.90, "crowd_score": 0.15, "wait_risk": 0.05, "solo_friendly": 0.95, "date_friendly": 0.30, "recovery_value": 0.85}},
    {"poi_id": "book-004", "poi_name": "儿童绘本馆", "poi_category": "bookstore",
     "reviews": ["带孩子来很好", "绘本种类多", "有点吵因为小朋友多", "有阅读活动"],
     "ground_truth": {"quiet_score": 0.25, "crowd_score": 0.60, "wait_risk": 0.20, "solo_friendly": 0.25, "date_friendly": 0.30, "recovery_value": 0.40}},
    {"poi_id": "book-005", "poi_name": "独立书店", "poi_category": "bookstore",
     "reviews": ["选书品味很好", "经常有读书会", "空间不大但很温馨", "适合文艺青年"],
     "ground_truth": {"quiet_score": 0.65, "crowd_score": 0.40, "wait_risk": 0.15, "solo_friendly": 0.70, "date_friendly": 0.50, "recovery_value": 0.70}},
    {"poi_id": "book-006", "poi_name": "商场书店", "poi_category": "bookstore",
     "reviews": ["商场里人来人往", "书的种类不多", "有文创区可以逛", "周末人很多"],
     "ground_truth": {"quiet_score": 0.30, "crowd_score": 0.70, "wait_risk": 0.20, "solo_friendly": 0.50, "date_friendly": 0.45, "recovery_value": 0.35}},
    {"poi_id": "book-007", "poi_name": "社区图书馆", "poi_category": "bookstore",
     "reviews": ["免费安静", "适合学习", "座位充足", "空调给力"],
     "ground_truth": {"quiet_score": 0.95, "crowd_score": 0.25, "wait_risk": 0.05, "solo_friendly": 0.95, "date_friendly": 0.20, "recovery_value": 0.80}},

    # museum entries (7)
    {"poi_id": "mus-001", "poi_name": "深圳博物馆", "poi_category": "museum",
     "reviews": ["了解深圳历史", "免费参观", "空调很足", "适合一个人慢慢看"],
     "ground_truth": {"quiet_score": 0.80, "crowd_score": 0.40, "wait_risk": 0.20, "solo_friendly": 0.85, "date_friendly": 0.50, "recovery_value": 0.70}},
    {"poi_id": "mus-002", "poi_name": "当代艺术馆", "poi_category": "museum",
     "reviews": ["展览很有意思", "人不多可以慢慢看", "拍照很出片", "适合文艺青年"],
     "ground_truth": {"quiet_score": 0.75, "crowd_score": 0.35, "wait_risk": 0.15, "solo_friendly": 0.80, "date_friendly": 0.60, "recovery_value": 0.70}},
    {"poi_id": "mus-003", "poi_name": "科技馆", "poi_category": "museum",
     "reviews": ["适合带孩子来", "互动展项多", "周末人山人海", "排队时间长"],
     "ground_truth": {"quiet_score": 0.20, "crowd_score": 0.85, "wait_risk": 0.75, "solo_friendly": 0.30, "date_friendly": 0.35, "recovery_value": 0.35}},
    {"poi_id": "mus-004", "poi_name": "美术馆", "poi_category": "museum",
     "reviews": ["环境很安静", "适合一个人看展", "灯光很有氛围", "人不多"],
     "ground_truth": {"quiet_score": 0.85, "crowd_score": 0.25, "wait_risk": 0.10, "solo_friendly": 0.85, "date_friendly": 0.55, "recovery_value": 0.80}},
    {"poi_id": "mus-005", "poi_name": "自然博物馆", "poi_category": "museum",
     "reviews": ["恐龙化石很震撼", "适合亲子", "可以逛很久", "人比较多"],
     "ground_truth": {"quiet_score": 0.35, "crowd_score": 0.65, "wait_risk": 0.40, "solo_friendly": 0.45, "date_friendly": 0.40, "recovery_value": 0.50}},
    {"poi_id": "mus-006", "poi_name": "设计博物馆", "poi_category": "museum",
     "reviews": ["展览质量高", "空间设计感强", "人少清净", "适合寻找灵感"],
     "ground_truth": {"quiet_score": 0.80, "crowd_score": 0.20, "wait_risk": 0.10, "solo_friendly": 0.80, "date_friendly": 0.55, "recovery_value": 0.75}},
    {"poi_id": "mus-007", "poi_name": "民俗馆", "poi_category": "museum",
     "reviews": ["了解本地文化", "展品有特色", "位置偏远人少", "适合慢慢逛"],
     "ground_truth": {"quiet_score": 0.80, "crowd_score": 0.20, "wait_risk": 0.05, "solo_friendly": 0.75, "date_friendly": 0.45, "recovery_value": 0.65}},

    # spa entries (6)
    {"poi_id": "spa-001", "poi_name": "悦SPA", "poi_category": "spa",
     "reviews": ["做完按摩全身放松", "环境很高级", "技师手法好", "价格偏贵但值得"],
     "ground_truth": {"quiet_score": 0.90, "crowd_score": 0.20, "wait_risk": 0.30, "solo_friendly": 0.80, "date_friendly": 0.55, "recovery_value": 0.90}},
    {"poi_id": "spa-002", "poi_name": "温泉会所", "poi_category": "spa",
     "reviews": ["泡温泉很舒服", "周末人多要预约", "环境好", "适合情侣"],
     "ground_truth": {"quiet_score": 0.55, "crowd_score": 0.55, "wait_risk": 0.50, "solo_friendly": 0.50, "date_friendly": 0.80, "recovery_value": 0.75}},
    {"poi_id": "spa-003", "poi_name": "足疗店", "poi_category": "spa",
     "reviews": ["性价比高", "技师手法不错", "环境一般", "适合放松脚"],
     "ground_truth": {"quiet_score": 0.50, "crowd_score": 0.45, "wait_risk": 0.35, "solo_friendly": 0.70, "date_friendly": 0.30, "recovery_value": 0.65}},
    {"poi_id": "spa-004", "poi_name": "日式汤泉", "poi_category": "spa",
     "reviews": ["很安静很日式", "泡完很放松", "可以待很久", "适合一个人来"],
     "ground_truth": {"quiet_score": 0.85, "crowd_score": 0.30, "wait_risk": 0.25, "solo_friendly": 0.85, "date_friendly": 0.50, "recovery_value": 0.90}},
    {"poi_id": "spa-005", "poi_name": "泰式按摩", "poi_category": "spa",
     "reviews": ["按完很酸爽", "技师是泰国人", "环境有点暗", "适合减压"],
     "ground_truth": {"quiet_score": 0.70, "crowd_score": 0.35, "wait_risk": 0.30, "solo_friendly": 0.75, "date_friendly": 0.40, "recovery_value": 0.80}},
    {"poi_id": "spa-006", "poi_name": "高端水疗中心", "poi_category": "spa",
     "reviews": ["五星级体验", "价格很贵", "私密性好", "适合犒劳自己"],
     "ground_truth": {"quiet_score": 0.90, "crowd_score": 0.15, "wait_risk": 0.20, "solo_friendly": 0.70, "date_friendly": 0.60, "recovery_value": 0.85}},
]


def main() -> None:
    """Generate UGC truth set entry JSON files."""
    _ENTRIES_DIR.mkdir(parents=True, exist_ok=True)

    for entry in _ENTRIES:
        file_path = _ENTRIES_DIR / f"{entry['poi_id']}.json"
        file_path.write_text(
            json.dumps(entry, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    print(f"Generated {len(_ENTRIES)} UGC truth entries at {_ENTRIES_DIR}")


if __name__ == "__main__":
    main()
