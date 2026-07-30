import datetime, math, os

# 深圳（家辉位置，按常识取值，可微调）
SHENZHEN = {"name": "深圳", "lat": 22.54, "lon": 114.06}

# RSS enclosure 必须是绝对 URL（规范要求，X3 视界不解析相对路径）。
# 默认 GitHub Pages 固定域名，可用环境变量覆盖。
BASE_URL = os.getenv("BASE_URL", "https://elsewherrre.github.io/xtelink-daily")

# 本机 Clash 代理（访问 Wikipedia / Wikiquote / NOAA 等需代理）；
# CI 环境（GitHub Actions 海外 runner）不需要代理，设 NO_PROXY_ENV=1 禁用。
if os.getenv("NO_PROXY_ENV") or os.getenv("CI"):
    PROXIES = None
else:
    PROXIES = {"http": "http://127.0.0.1:7890", "https": "http://127.0.0.1:7890"}


from PIL import ImageFont

# 中/英文字体候选：macOS 本机 + Linux CI（GitHub Actions 装 fonts-noto-cjk）
_CN_FONTS = [
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/Supplemental/Songti.ttc",
    "/System/Library/Fonts/Supplemental/STSong.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
]
_EN_FONTS = [
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/System/Library/Fonts/Supplemental/Helvetica.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
]


def get_font(size, cn=False, bold=False):
    for p in (_CN_FONTS if cn else _EN_FONTS):
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def now_utc():
    return datetime.datetime.now(datetime.timezone.utc)


def date_str(d=None):
    d = d or now_utc()
    return d.strftime("%Y-%m-%d")


def rfc822(d=None):
    d = d or now_utc()
    return d.strftime("%a, %d %b %Y %H:%M:%S +0000")


def declination(d=None):
    """太阳直射点纬度（度），近似模型。"""
    d = d or now_utc()
    N = d.timetuple().tm_yday
    return 23.44 * math.sin(math.radians(360.0 / 365.0 * (N - 81)))


def season_north(d=None):
    d = d or now_utc()
    N = d.timetuple().tm_yday
    if N < 80 or N >= 355:
        return "冬季"
    if N < 172:
        return "春季"
    if N < 266:
        return "夏季"
    return "秋季"


RSS_CHANNEL = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>{title}</title>
    <link>{link}</link>
    <description>{description}</description>
    <language>zh-cn</language>
    <lastBuildDate>{build}</lastBuildDate>
{items}
  </channel>
</rss>"""

RSS_ITEM = """    <item>
      <title>{title}</title>
      <link>{link}</link>
      <guid isPermaLink="false">{guid}</guid>
      <pubDate>{pub}</pubDate>
      <enclosure url="{img}" length="{length}" type="image/jpeg"/>
      <description><![CDATA[<img src="{img}"/><p>{desc}</p>]]></description>
    </item>"""


def build_rss(title, description, items, link=None):
    link = link or BASE_URL
    return RSS_CHANNEL.format(title=title, link=link, description=description,
                              build=rfc822(), items="\n".join(items))


def build_item(title, img_rel, desc, guid=None, length=0, link=None):
    """img_rel: 以 / 开头的相对路径或完整 http URL；输出一律为绝对 URL。"""
    link = link or BASE_URL
    if img_rel.startswith("http"):
        img = img_rel
    else:
        img = BASE_URL.rstrip("/") + img_rel
    guid = guid or img
    desc = (desc or "").replace("\n", "<br/>")
    return RSS_ITEM.format(title=title, link=link, pub=rfc822(), img=img,
                           desc=desc, guid=guid, length=length)
