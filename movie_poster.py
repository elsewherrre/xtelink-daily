import os, re, sys, io
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import BASE_URL, PROXIES, date_str, build_rss, build_item, now_utc, get_font
from PIL import Image, ImageDraw, ImageFont, ImageOps
import requests

PUB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "public")
IMG_DIR = os.path.join(PUB, "img")
os.makedirs(IMG_DIR, exist_ok=True)

FONTS = "/System/Library/Fonts"
SUP = "/System/Library/Fonts/Supplemental"

# 预置经典电影（en 名用于 Wikiquote/Wikipedia 检索，cn 名用于展示）
MOVIES = [
    ("The Shawshank Redemption", "肖申克的救赎"),
    ("Forrest Gump", "阿甘正传"),
    ("The Godfather", "教父"),
    ("Gone with the Wind", "乱世佳人"),
    ("Casablanca", "卡萨布兰卡"),
    ("The Dark Knight", "黑暗骑士"),
    ("Inception", "盗梦空间"),
    ("Titanic", "泰坦尼克号"),
    ("Schindler's List", "辛德勒的名单"),
    ("The Matrix", "黑客帝国"),
]

STOP = set("a an the of to and or but is are was were be been being in on at by for with from as it its this that these those i you he she we they me my your his her our their not no yes do does did have has had will would can could should may might must am into over under than then so if while he's she's i'm you're it's".split())
DISCOURSE = set("frankly honestly basically actually sadly unfortunately fortunately literally simply generally dear well yeah okay yes no".split())




def tokenize(text):
    # 英文词顺带一个尾标点；中文逐字；其它标点独立
    return [m.group() for m in re.finditer(r"[A-Za-z0-9']+[;.,:!?]?|[\u4e00-\u9fff]|[^\s]", text or "")]


def _is_ascii_char(ch):
    return bool(re.match(r"[A-Za-z0-9]", ch))


def _is_ascii_token(tk):
    return bool(tk) and _is_ascii_char(tk[0])


def wrap_text(text, font, max_w):
    lines, cur = [], ""
    for tk in tokenize(text):
        sep = " " if cur and _is_ascii_token(cur) and _is_ascii_token(tk) else ""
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


def _get(url, params=None, timeout=25):
    headers = {"User-Agent": "xtelink-bot/1.0 (daily poster generator)"}
    try:
        return requests.get(url, params=params, timeout=timeout, proxies=PROXIES, headers=headers)
    except Exception as e:
        print("  [net] fail", url, e)
        return None


def fetch_wikiquote(en_title):
    api = "https://en.wikiquote.org/w/api.php"
    params = {"action": "query", "titles": en_title, "prop": "revisions",
              "rvprop": "content", "rvslots": "main", "format": "json"}
    r = _get(api, params)
    if not r:
        return ""
    try:
        data = r.json()
        for p in data.get("query", {}).get("pages", {}).values():
            revs = p.get("revisions", [])
            if revs:
                rev = revs[0]
                if "slots" in rev:
                    return rev["slots"]["main"]["*"]
                if "*" in rev:
                    return rev["*"]
    except Exception:
        pass
    return ""


def extract_quotes(wikitext):
    quotes, in_q = [], False
    for line in wikitext.splitlines():
        if re.match(r'^==+\s*Quotes\s*==+', line, re.I):
            in_q = True
            continue
        if in_q and re.match(r'^==+', line):
            in_q = False
        if in_q:
            m = re.search(r'["“]([^"”]{15,200})["”]', line)
            if m:
                quotes.append(m.group(1))
    if not quotes:
        quotes = re.findall(r'["“]([^"”]{15,200})["”]', wikitext)
    return quotes


def keyword_from(quote):
    """按核心句义筛一个单词：去停用词+话语标记后取最长实词（简化启发）。"""
    words = re.findall(r"[A-Za-z']+", quote)
    cands = []
    for w in words:
        base = re.sub(r"'(s|re|m|ll|ve|d|t)$", "", w.lower()).strip("'")
        if base and base not in STOP and base not in DISCOURSE and len(base) > 2:
            cands.append(base)
    if not cands:
        return ""
    cands.sort(key=lambda w: (-len(w), w))
    return cands[0].capitalize()


def fetch_zh_quote(cn_title):
    api = "https://zh.wikiquote.org/w/api.php"
    params = {"action": "query", "titles": cn_title, "prop": "revisions",
              "rvprop": "content", "rvslots": "main", "format": "json", "redirects": "1"}
    r = _get(api, params)
    if not r:
        return ""
    try:
        data = r.json()
        for p in data.get("query", {}).get("pages", {}).values():
            revs = p.get("revisions", [])
            if revs:
                rev = revs[0]
                wt = rev["slots"]["main"]["*"] if "slots" in rev else rev.get("*", "")
                qs = re.findall(r'["“「『]([^"”」』]{4,120})["”」』]', wt)
                if qs:
                    return qs[0]
    except Exception:
        pass
    return ""


def fetch_poster(en_title):
    # REST summary API 拿主图，比 pageimages 稳
    title = en_title.replace(" ", "_")
    url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{title}"
    r = _get(url)
    if not r:
        return None
    try:
        data = r.json()
        src = data.get("originalimage", {}).get("source") or data.get("thumbnail", {}).get("source")
        if src:
            ir = _get(src)
            if ir:
                return ir.content
    except Exception:
        pass
    return None


def make_poster(img_bytes, en, zh, kw, cn_name):
    img = Image.open(io.BytesIO(img_bytes)).convert("RGB")
    W, H = 800, 1200
    still = ImageOps.fit(img, (W, 680), method=Image.LANCZOS)
    still = ImageOps.grayscale(still)
    still = ImageOps.autocontrast(still)
    cv = Image.new("RGB", (W, H), "white")
    cv.paste(still, (0, 0))
    d = ImageDraw.Draw(cv)
    d.line([(0, 680), (W, 680)], fill="#333", width=3)
    f_en = get_font(30)
    y = 725
    for line in wrap_text(en, f_en, W - 80):
        d.text((40, y), line, font=f_en, fill="#111")
        y += 42
    f_zh = get_font(24, cn=True)
    for line in wrap_text(zh or "", f_zh, W - 80):
        d.text((40, y), line, font=f_zh, fill="#555")
        y += 34
    f_kw = get_font(76)
    d.text((40, y + 14), kw, font=f_kw, fill="#0a3d0a")
    f_t = get_font(22, cn=True)
    d.text((40, H - 50), cn_name, font=f_t, fill="#777")
    return cv


def main():
    d = now_utc()
    ds = date_str(d)
    idx = int(d.strftime("%j")) % len(MOVIES)
    en_title, cn_name = MOVIES[idx]
    print("movie:", en_title, "/", cn_name)

    wt = fetch_wikiquote(en_title)
    quotes = extract_quotes(wt)
    if quotes:
        en = quotes[0]
    else:
        en = "Frankly, my dear, I don't give a damn."
    zh = fetch_zh_quote(cn_name)
    kw = keyword_from(en)
    print("  en :", en)
    print("  zh :", zh)
    print("  kw :", kw)

    img_bytes = fetch_poster(en_title)
    out_img = os.path.join(IMG_DIR, f"movie_{ds}.jpg")
    if img_bytes:
        cv = make_poster(img_bytes, en, zh, kw, cn_name)
    else:
        cv = Image.new("RGB", (800, 1200), "white")
        ImageDraw.Draw(cv).text((40, 560), "（无截图）", fill="#999")
    cv.save(out_img, "JPEG", quality=85)

    parts = [f"EN: {en}"]
    if zh:
        parts.append(f"ZH: {zh}")
    parts.append(f"关键词: {kw}")
    desc = "\n".join(parts)
    item = build_item(f"{cn_name} {ds}", f"/img/movie_{ds}.jpg", desc,
                      length=os.path.getsize(out_img))
    rss = build_rss("每日电影台词海报", "每天一张电影台词海报，推送到悦星瞳X3", [item], self_name="movie.xml")
    with open(os.path.join(PUB, "movie.xml"), "w", encoding="utf-8") as f:
        f.write(rss)
    print("  feed ->", os.path.join(PUB, "movie.xml"))
    print("  img  ->", out_img, os.path.getsize(out_img), "bytes")


if __name__ == "__main__":
    main()
