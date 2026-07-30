import os, re, sys, io, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import SHENZHEN, BASE_URL, PROXIES, date_str, build_rss, build_item, now_utc, declination, get_font
from PIL import Image, ImageDraw, ImageFont, ImageOps
import requests

PUB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "public")
IMG_DIR = os.path.join(PUB, "img")
os.makedirs(IMG_DIR, exist_ok=True)

FONTS = "/System/Library/Fonts"
SUP = "/System/Library/Fonts/Supplemental"

KNOWLEDGE = [
    "赤道低压带随太阳直射点季节移动，7月北推至北纬10°—15°，是南亚、东亚季风水汽北上的主要动力。",
    "副热带高压控制下，空气下沉增温，所以夏季长江中下游的伏旱往往晴朗少雨、高温闷热。",
    "信风从副热带高压吹向赤道低压，北半球为东北信风，南半球为东南信风，方向由地转偏向力决定。",
    "西风带位于副热带高压与副极地低压之间，中纬度风暴、锋面大多沿西风带自西向东移动。",
    "极地东风与西风带交汇的极锋，是中高纬度气旋生成的重要区域，影响我国北方寒潮路径。",
    "海陆热力差异使亚洲夏季形成低压、冬季形成高压，是季风环流最直接的成因。",
    "云图上的白色并不是天空，而是高空浓密云层；云层越白、越厚实，对流通常越强。",
    "台风生成需要海面温度≥26.5℃、足够大的地转偏向力和弱垂直风切变，缺一不可。",
    "深圳处于副热带高压南侧的偏南气流影响下，夏季水汽充沛，午后热雷雨频繁。",
    "厄尔尼诺年，赤道东太平洋海温异常偏高，会通过大气遥相关影响全球降水格局。",
]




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


def _get(url, params=None, timeout=30):
    headers = {"User-Agent": "xtelink-bot/1.0 (daily geo poster)"}
    try:
        return requests.get(url, params=params, timeout=timeout, proxies=PROXIES, headers=headers)
    except Exception as e:
        print("  [net] fail", url, e)
        return None


def fetch_cloud_map(date_str):
    """NOAA GIBS WMS 取深圳附近云图。"""
    # bbox: lon,lat 左下/右上，约 2 度范围
    minlon, maxlon = SHENZHEN["lon"] - 1.0, SHENZHEN["lon"] + 1.0
    minlat, maxlat = SHENZHEN["lat"] - 1.0, SHENZHEN["lat"] + 1.0
    url = (
        "https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi"
        "?SERVICE=WMS&REQUEST=GetMap&VERSION=1.1.1"
        "&LAYERS=MODIS_Terra_CorrectedReflectance_TrueColor"
        "&STYLES=&SRS=EPSG:4326"
        f"&BBOX={minlon},{minlat},{maxlon},{maxlat}"
        "&WIDTH=600&HEIGHT=600&FORMAT=image/jpeg"
        f"&TIME={date_str}"
    )
    r = _get(url, timeout=40)
    if r and r.status_code == 200 and len(r.content) > 1000:
        try:
            img = Image.open(io.BytesIO(r.content)).convert("RGB")
            img = ImageOps.grayscale(img)
            img = ImageOps.autocontrast(img)
            return img
        except Exception:
            pass
    print("  cloud map fallback (status", r.status_code if r else None, "len", len(r.content) if r else 0, ")")
    return None


def draw_pressure_map(width=760, height=540, dec=0):
    """绘制全球气压带风带简笔平面图（按 declination 偏移）。"""
    img = Image.new("RGB", (width, height), "white")
    d = ImageDraw.Draw(img)
    # 基准赤道位置（随 declination 北移：北半球夏季向上）
    y_eq = height // 2 - int(dec * 2.5)
    band_h = 44
    spacing = 86  # 相邻气压带中心间距
    bands = [
        ("极地高压", -3, "#5a5a5a", "#fff"),
        ("副极地低压\n西风带 →", -2, "#cfcfcf", "#222"),
        ("副热带高压", -1, "#8f8f8f", "#fff"),
        (f"赤道低压\n北移{dec:.0f}° · 信风 ↘↗", 0, "#ededed", "#222"),
        ("副热带高压", 1, "#8f8f8f", "#fff"),
        ("副极地低压\n西风带 →", 2, "#cfcfcf", "#222"),
        ("极地高压", 3, "#5a5a5a", "#fff"),
    ]
    f = get_font(15, cn=True)
    f_small = get_font(12, cn=True)
    for label, idx, bg, fg in bands:
        cy = y_eq + idx * spacing
        x0, y0 = 20, cy - band_h // 2
        d.rectangle([x0, y0, width - 20, cy + band_h // 2], fill=bg, outline="#999")
        for i, line in enumerate(label.split("\n")):
            txt = line.strip()
            bbox = d.textbbox((0, 0), txt, font=f if i == 0 else f_small)
            tw = bbox[2] - bbox[0]
            th = bbox[3] - bbox[1]
            tx = (width - tw) // 2
            ty = cy - (len(label.split("\n")) * 18) // 2 + i * 20
            d.text((tx, ty), txt, font=f if i == 0 else f_small, fill=fg)
    # 标题
    d.text((20, 12), "全球气压带风带 · 当前季节偏移", font=get_font(18, cn=True, bold=True), fill="#222")
    return img


def make_dashboard(pressure_img, cloud_img, knowledge, date_label):
    W, H = 800, 1200
    cv = Image.new("RGB", (W, H), "#f4f1ea")
    d = ImageDraw.Draw(cv)
    # 气压带图
    pressure_img = pressure_img.resize((760, 540), Image.LANCZOS)
    cv.paste(pressure_img, (20, 20))
    # 分隔
    d.line([(20, 580), (W - 20, 580)], fill="#bbb", width=2)
    # 左下云图
    if cloud_img:
        cloud_img = cloud_img.resize((360, 360), Image.LANCZOS)
        cv.paste(cloud_img, (20, 610))
    else:
        d.rectangle([(20, 610), (380, 970)], fill="#e0e0e0", outline="#bbb")
        d.text((120, 780), "（云图暂不可用）", font=get_font(18, cn=True), fill="#777")
    d.text((20, 980), f"深圳 {date_label} 附近云图", font=get_font(16, cn=True), fill="#555")
    # 右下知识
    d.rectangle([(420, 610), (W - 20, 970)], fill="white", outline="#bbb")
    d.text((440, 630), "今日一知", font=get_font(20, cn=True, bold=True), fill="#222")
    y = 670
    f_k = get_font(20, cn=True)
    for line in wrap_text(knowledge, f_k, W - 480):
        d.text((440, y), line, font=f_k, fill="#333")
        y += 30
    # 底部说明
    d.text((20, H - 50), "数据来源：气压带风带=程序化模型  云图=NOAA GIBS", font=get_font(14, cn=True), fill="#888")
    return cv


def main():
    d = now_utc()
    ds = date_str(d)
    dec = declination(d)
    pressure = draw_pressure_map(dec=dec)
    cloud = fetch_cloud_map(ds)
    know = KNOWLEDGE[int(d.strftime("%j")) % len(KNOWLEDGE)]
    dashboard = make_dashboard(pressure, cloud, know, ds)
    out_img = os.path.join(IMG_DIR, f"geo_{ds}.jpg")
    dashboard.save(out_img, "JPEG", quality=85)
    desc = f"气压带风带当前季节偏移：太阳直射点纬度 {dec:+.1f}°。今日知识：{know}"
    item = build_item(f"地理气候看板 {ds}", f"/img/geo_{ds}.jpg", desc,
                      length=os.path.getsize(out_img))
    rss = build_rss("每日地理气候看板", "全球气压带风带、地区云图与气候知识，推送到悦星瞳X3", [item], self_name="geo.xml")
    with open(os.path.join(PUB, "geo.xml"), "w", encoding="utf-8") as f:
        f.write(rss)
    print("geo feed ->", os.path.join(PUB, "geo.xml"))
    print("geo img  ->", out_img, os.path.getsize(out_img), "bytes")
    print("knowledge:", know[:50])


if __name__ == "__main__":
    main()
