import os, re, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import SHENZHEN, BASE_URL, date_str, build_rss, build_item, now_utc, get_font
from PIL import Image, ImageDraw, ImageFont

PUB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "public")
IMG_DIR = os.path.join(PUB, "img")
os.makedirs(IMG_DIR, exist_ok=True)

FONTS = "/System/Library/Fonts"
SUP = "/System/Library/Fonts/Supplemental"

# 行星轨道半长轴（AU）、恒星周期（年）、简笔画布轨道半径（px）
PLANETS = [
    ("水星", 0.39, 0.24, 36),
    ("金星", 0.72, 0.62, 54),
    ("地球", 1.00, 1.00, 78),
    ("火星", 1.52, 1.88, 104),
    ("木星", 5.20, 11.86, 130),
    ("土星", 9.58, 29.46, 150),
    ("天王星", 19.22, 84.02, 162),
    ("海王星", 30.05, 164.8, 172),
]
AU_KM = 149_597_870.7
SPEED_WALK = 5.0
SPEED_BIKE = 20.0
SPEED_CAR = 100.0
SPEED_ROCKET = 11.0 * 3600  # 11 km/s = 39600 km/h




def tokenize(text):
    return [m.group() for m in re.finditer(r"[A-Za-z0-9']+[;.,:!?]?|[\u4e00-\u9fff]|[^\s]", text or "")]


def _is_ascii_char(ch):
    return bool(re.match(r"[A-Za-z0-9]", ch))


def wrap_text(text, font, max_w):
    lines, cur = [], ""
    for tk in tokenize(text):
        sep = " " if cur and _is_ascii_char(cur[-1]) and _is_ascii_char(tk[0]) else ""
        test = cur + sep + tk
        if font.getlength(test) <= max_w:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = tk
    if cur:
        lines.append(cur)
    return lines


def planet_angle(day_of_year, period_years, offset=0):
    """简化：按日期在轨道上的平均相位（弧度）。"""
    return (day_of_year / (365.25 * period_years) * 2 * math.pi + offset) % (2 * math.pi)


def draw_solar_system(day_of_year, utc_hour):
    W, H = 760, 520
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    cx, cy = W // 2, H // 2 + 10
    # 太阳
    d.ellipse([(cx - 12, cy - 12), (cx + 12, cy + 12)], fill="#333")
    d.text((cx - 7, cy - 7), "日", font=get_font(11, cn=True), fill="white")
    # 轨道圈
    for _, _, _, r in PLANETS:
        d.ellipse([(cx - r, cy - r), (cx + r, cy + r)], outline="#ccc", width=1)
    # 行星
    for name, au, period, r in PLANETS:
        theta = planet_angle(day_of_year, period, offset=0)
        px = cx + r * math.cos(theta)
        py = cy + r * math.sin(theta)
        pr = 7 if name == "木星" or name == "土星" else 5
        fill = "#4f7a3a" if name == "地球" else "#777"
        d.ellipse([(px - pr, py - pr), (px + pr, py + pr)], fill=fill, outline="#333")
        if name == "地球":
            # 标"我"：简化取正午，我在地球朝向太阳一侧
            earth_to_sun = (-math.cos(theta), -math.sin(theta))
            me_r = 18
            mx = px + earth_to_sun[0] * me_r
            my = py + earth_to_sun[1] * me_r
            d.ellipse([(mx - 5, my - 5), (mx + 5, my + 5)], fill="#0a3d0a", outline="white", width=2)
            d.text((mx + 8, my - 8), "我", font=get_font(13, cn=True), fill="#0a3d0a")
    # 标题
    d.text((16, 10), "太阳系 · 我的位置与各行星距离", font=get_font(18, cn=True, bold=True), fill="#222")
    d.text((16, 36), "（简笔非比例 · 火箭按 11 km/s 估算）", font=get_font(13, cn=True), fill="#888")
    return img


def format_time(hours):
    if hours == 0:
        return "—"
    if hours < 1:
        return f"{hours*60:.0f} 分钟"
    if hours < 24:
        return f"{hours:.0f} 小时"
    days = hours / 24
    if days < 365:
        return f"{days:.0f} 天"
    years = days / 365.25
    if years < 100:
        return f"{years:.1f} 年"
    return f"{years:.0f} 年"


def draw_icon_walk(d, cx, cy, size=18):
    # 小人：头+身体+腿
    d.ellipse([(cx - size//3, cy - size//2), (cx + size//3, cy - size//6)], fill="#444")
    d.line([(cx, cy - size//6), (cx, cy + size//3)], fill="#444", width=2)
    d.line([(cx, cy), (cx - size//3, cy + size//2)], fill="#444", width=2)
    d.line([(cx, cy), (cx + size//3, cy + size//2)], fill="#444", width=2)


def draw_icon_bike(d, cx, cy, size=18):
    d.ellipse([(cx - size//2, cy - size//4), (cx - size//4, cy + size//4)], outline="#444", width=2)
    d.ellipse([(cx + size//4, cy - size//4), (cx + size//2, cy + size//4)], outline="#444", width=2)
    d.line([(cx - size//3, cy), (cx, cy - size//3), (cx + size//3, cy)], fill="#444", width=2)


def draw_icon_car(d, cx, cy, size=18):
    d.rectangle([(cx - size//2, cy - size//4), (cx + size//2, cy + size//6)], fill="#444")
    d.ellipse([(cx - size//2 + 2, cy + size//6), (cx - size//4, cy + size//3)], fill="#444")
    d.ellipse([(cx + size//4, cy + size//6), (cx + size//2 - 2, cy + size//3)], fill="#444")


def draw_icon_rocket(d, cx, cy, size=18):
    d.polygon([(cx, cy - size//2), (cx + size//3, cy + size//3), (cx - size//3, cy + size//3)], fill="#444")
    d.line([(cx - size//4, cy + size//3), (cx - size//3, cy + size//2)], fill="#444", width=2)
    d.line([(cx + size//4, cy + size//3), (cx + size//3, cy + size//2)], fill="#444", width=2)


def make_dashboard(solar_img, rows):
    W, H = 800, 1200
    cv = Image.new("RGB", (W, H), "#f4f1ea")
    d = ImageDraw.Draw(cv)
    # 太阳系图
    solar_img = solar_img.resize((760, 520), Image.LANCZOS)
    cv.paste(solar_img, (20, 20))
    d.line([(20, 560), (W - 20, 560)], fill="#bbb", width=2)
    # 表格
    y0 = 580
    f_th = get_font(14, cn=True)
    f_td = get_font(15, cn=True)
    cols = [20, 120, 300, 430, 560, 690]
    headers = ["行星", "距我", "走路", "骑车", "开车", "火箭"]
    for i, h in enumerate(headers):
        d.text((cols[i] + 10, y0 + 8), h, font=f_th, fill="#555")
    row_h = 70
    for idx, row in enumerate(rows):
        y = y0 + 36 + idx * row_h
        # 行底色交替
        if idx % 2 == 0:
            d.rectangle([(20, y), (W - 20, y + row_h - 4)], fill="#fff")
        # 行星名 + 小圆点
        d.ellipse([(cols[0] + 10, y + 26), (cols[0] + 22, y + 38)], fill="#777")
        d.text((cols[0] + 28, y + 20), row["name"], font=f_td, fill="#222")
        # 距离
        d.text((cols[1] + 10, y + 20), row["dist"], font=f_td, fill="#222")
        # 图标 + 时间
        icon_funcs = [draw_icon_walk, draw_icon_bike, draw_icon_car, draw_icon_rocket]
        times = [row["walk"], row["bike"], row["car"], row["rocket"]]
        for i, (icon, t) in enumerate(zip(icon_funcs, times)):
            cx = cols[i + 2] + 20
            cy = y + 22
            icon(d, cx, cy)
            d.text((cols[i + 2] + 42, y + 18), t, font=get_font(13, cn=True), fill="#444")
    return cv


def main():
    d = now_utc()
    ds = date_str(d)
    day_of_year = int(d.strftime("%j"))
    utc_hour = d.hour + d.minute / 60.0

    solar_img = draw_solar_system(day_of_year, utc_hour)

    # 地球位置矢量（简化：在轨道上按 day_of_year）
    earth_theta = planet_angle(day_of_year, 1.0, offset=0)
    earth_vec = (math.cos(earth_theta), math.sin(earth_theta))

    rows = []
    for name, au, period, r_px in PLANETS:
        theta = planet_angle(day_of_year, period, offset=0)
        p_vec = (au * math.cos(theta), au * math.sin(theta))
        if name == "地球":
            dist_km = 0.0
        else:
            dist_au = math.hypot(p_vec[0] - earth_vec[0], p_vec[1] - earth_vec[1])
            dist_km = dist_au * AU_KM
        row = {
            "name": name,
            "dist": "0" if dist_km == 0 else f"{dist_km/1e8:.1f}亿 km",
            "walk": format_time(dist_km / SPEED_WALK),
            "bike": format_time(dist_km / SPEED_BIKE),
            "car": format_time(dist_km / SPEED_CAR),
            "rocket": format_time(dist_km / SPEED_ROCKET),
        }
        rows.append(row)

    dashboard = make_dashboard(solar_img, rows)
    out_img = os.path.join(IMG_DIR, f"solar_{ds}.jpg")
    dashboard.save(out_img, "JPEG", quality=85)
    desc = "今日太阳系距离：" + "、".join([f"{r['name']}{r['dist']}" for r in rows[:4]]) + "……"
    item = build_item(f"太阳系距离看板 {ds}", f"/img/solar_{ds}.jpg", desc,
                      length=os.path.getsize(out_img))
    rss = build_rss("每日太阳系距离看板", "太阳系简笔图、我的位置与到各行星距离/耗时，推送到悦星瞳X3", [item], self_name="solar.xml")
    with open(os.path.join(PUB, "solar.xml"), "w", encoding="utf-8") as f:
        f.write(rss)
    print("solar feed ->", os.path.join(PUB, "solar.xml"))
    print("solar img  ->", out_img, os.path.getsize(out_img), "bytes")


if __name__ == "__main__":
    main()
