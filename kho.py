#!/usr/bin/env python3
"""Giao diện kho phim trên máy này: python3 kho.py → http://127.0.0.1:8765
Bấm "Tạo phim" sẽ chạy Claude Code ngầm với quyền tự ghi file và chạy lệnh."""
import html, json, mimetypes, os, re, shutil, signal, subprocess, sys, threading, time, unicodedata, urllib.error, urllib.request, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

ROOT = Path(__file__).resolve().parent
FILMS = ROOT / "films"
PORT = int(os.environ.get("KHO_PORT", 8765))
OPEN = "open" if sys.platform == "darwin" else "xdg-open"
CLAUDE = os.environ.get("KHO_CLAUDE") or shutil.which("claude")
TPL = {t["id"]: t for t in json.loads((ROOT / "templates.json").read_text()) if (ROOT / t["path"]).exists()}  # chỉ hiện mẫu đã tải về
MEDIA = {".webp", ".png", ".jpg", ".jpeg", ".gif", ".mp4", ".mp3", ".srt", ".ttf"}  # không phục vụ HTML/JS của repo tải về: chúng sẽ gọi được API này
VOICES = {v["id"]: v for v in json.loads((ROOT / "voices.json").read_text())}
LANGS = {v["locale"].split("-")[0] for v in VOICES.values()}
RATES = {"cham": "-12%", "vua": "+0%", "nhanh": "+12%"}
SAMPLES = {"en": "Every great story begins with a single question.", "vi": "Mỗi câu chuyện hay đều bắt đầu từ một câu hỏi.", "es": "Toda gran historia comienza con una sola pregunta.",
           "fr": "Toute grande histoire commence par une simple question.", "de": "Jede große Geschichte beginnt mit einer einzigen Frage.", "pt": "Toda grande história começa com uma única pergunta.",
           "it": "Ogni grande storia comincia con una sola domanda.", "ru": "Каждая великая история начинается с одного вопроса.", "ja": "すべての物語は、ひとつの問いから始まります。", "ko": "모든 위대한 이야기는 하나의 질문에서 시작됩니다.",
           "zh": "每一个伟大的故事，都始于一个问题。", "hi": "हर महान कहानी एक सवाल से शुरू होती है।", "ar": "كل قصة عظيمة تبدأ بسؤال واحد.", "id": "Setiap kisah hebat dimulai dari satu pertanyaan.",
           "th": "ทุกเรื่องราวที่ยิ่งใหญ่เริ่มต้นจากคำถามเดียว", "tr": "Her büyük hikâye tek bir soruyla başlar.", "nl": "Elk groot verhaal begint met één vraag.", "pl": "Każda wielka historia zaczyna się od jednego pytania."}
RATIOS = {"ngang": "ngang 16:9, 1920×1080", "doc": "dọc 9:16, 1080×1920",
          "cahai": "cả hai: bản chính ngang 16:9 (1920×1080) là phim.mp4, và bản dọc 9:16 (1080×1920) là phim-doc.mp4 với bố cục sắp lại cho khung dọc, không chỉ cắt hai bên"}
MOODS = {"": "", "hung": "hùng tráng, điện ảnh", "vui": "vui tươi, năng lượng", "bian": "bí ẩn, hồi hộp", "am": "ấm áp, xúc động", "hai": "hài hước", "nghiem": "nghiêm túc, đáng tin"}
CF = ROOT / "engines/clipforge"  # máy cắt video dài thành clip dọc, chạy riêng ở CF_PORT
CLIPS = ROOT / "clips"
CF_PORT = int(os.environ.get("KHO_CLIP_PORT", 7860))
CF_STYLES = {"auto": "Tự chọn", **{f.parent.name: json.loads(f.read_text())["name"] for f in sorted(CF.glob("styles/*/style.json"))}}
CF_LENGTHS = {"under30", "30to60", "60to90", "90to180"}
VIDEO = {".mp4", ".mov", ".mkv", ".webm", ".m4v", ".avi"}
procs, lock, cf_lock = {}, threading.Lock(), threading.Lock()


class Bad(Exception):
    def __init__(self, msg, code=400):
        super().__init__(msg); self.code = code


def slugify(s):
    s = unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "D")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s)[:48].strip("-") or "phim"


def read_log(d):
    """→ (sự kiện kết thúc hoặc None, các bước gần nhất)"""
    end, steps = None, []
    try:
        lines = (d / "job.jsonl").read_text(errors="replace").splitlines()
    except FileNotFoundError:
        return end, steps
    for line in lines:
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if not isinstance(e, dict) or e.get("parent_tool_use_id"):
            continue
        if e.get("type") == "result":
            end = e
        elif e.get("type") == "assistant":
            for c in e["message"]["content"]:
                if c.get("type") == "text" and c["text"].strip():
                    steps.append(c["text"].strip()[:400])
                elif c.get("type") == "tool_use":
                    i = c.get("input") or {}
                    name = Path(str(i.get("file_path") or "")).name
                    label = {"Read": f"Đọc {name}", "Write": f"Viết {name}", "Edit": f"Sửa {name}", "Bash": "Chạy lệnh"}.get(c["name"], c["name"])
                    step = "· " + str(i.get("description") or label).strip()[:160]
                    if steps[-1:] != [step]:
                        steps.append(step)
    return end, steps[-6:]


def alive(d, job):
    p = procs.get(d.name)
    if p:
        return p.poll() is None
    try:  # tiến trình do lần chạy kho.py trước mở; so giờ khởi động để không nhầm pid đã cấp lại
        return bool(job["pstart"]) and proc_start(job["pid"]) == job["pstart"]
    except (OSError, KeyError):
        return False


def proc_start(pid):
    o = subprocess.run(["ps", "-o", "stat=,lstart=", "-p", str(int(pid))], capture_output=True, text=True, env={**os.environ, "LC_ALL": "C"}).stdout.split(None, 1)
    return o[1].strip() if len(o) == 2 and o[0][0] != "Z" else None


def page_title(d, topic=None):
    f = d / "index.html"
    m = re.search(r"<title>([^<]+)</title>", f.read_text(errors="replace")) if f.exists() else None
    return html.unescape(m[1]) if m else topic or d.name.replace("-", " ").capitalize()


def load(d):
    try:
        return json.loads((d / "job.json").read_text())
    except FileNotFoundError:
        return {}


def save(d, job):
    tmp = d / "job.json.tmp"
    tmp.write_text(json.dumps(job, ensure_ascii=False, indent=1)); tmp.replace(d / "job.json")


def script(d):
    """Kịch bản chờ duyệt (Claude ghi, nên kiểm lại từng trường) hoặc None"""
    try:
        k = json.loads((d / "kich-ban.json").read_text())
        img = lambda x: x if re.fullmatch(r"phac-\d+\.(jpg|png|webp)", str(x)) and (d / x).is_file() else ""
        scenes = [dict(secs=round(float(c.get("secs") or 0), 1), say=str(c.get("say") or ""), vi=str(c.get("vi") or ""), show=str(c.get("show") or ""), img=img(c.get("img"))) for c in k["scenes"]]
        return dict(title=str(k.get("title") or ""), idea=str(k.get("idea") or ""), scenes=scenes) if scenes else None
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def lang_of(p):
    m = re.match(r"phim-([a-z]{2,3})(-doc)?\.", p.name)
    return m[1] if m and m[1] in LANGS else ""


def film(d):
    job = load(d)
    act = job.get("act", "")
    mp4 = d / "phim.mp4"
    if not mp4.exists() and (not job or act in ("edit", "lang")):
        mp4 = next((x for x in sorted(d.glob("*.mp4")) if not lang_of(x) and x.name != "ban-truoc.mp4"), mp4)
    has = mp4.exists()
    if not job and not has:
        return None
    end, steps = read_log(d) if job else (None, [])
    if job.get("queued"):
        status, end, steps = "queued", None, []
    elif job and alive(d, job):
        status = "running"
    elif script(d) and (act == "script" or act == "build" and not has):  # dựng hỏng thì quay về kịch bản, không mất công duyệt
        status = "review"
    elif act == "lang" and has:  # phim gốc không bị đụng tới, bản nào thiếu thì báo ở warn
        status = "done"
    elif job.get("stopped"):
        status = "stopped"
    elif has and (not job or end and not end.get("is_error")):
        status = "done"
    else:
        status = "error"
    url = lambda p: f"/{p.relative_to(ROOT)}?{int(p.stat().st_mtime)}"
    poster = next((p for p in (d / "poster.jpg", d / "poster.webp") if p.exists()), None)
    note = str(end.get("result") or "")[:1500] if end else ""
    broken = status not in ("queued", "running") and bool(act) and (bool(job.get("stopped")) or not end or bool(end.get("is_error")))
    if (status == "error" or broken and not job.get("stopped")) and not note:
        ef = d / "job.err"
        note = (ef.read_text(errors="replace").strip()[-600:] if ef.exists() else "") or "Claude dừng giữa chừng."
    warn = ""
    if status == "review" and (broken or act == "build") or status == "done" and act == "lang" and broken:
        warn = "Lần chạy gần nhất bị dừng giữa chừng" + (": " + note if note else ".")
    lost = [x["lang"] for x in job.get("langs", []) if not (d / f"phim-{x['lang']}.mp4").exists()] if act == "lang" and status == "done" else []
    kb = script(d) if status == "review" else None
    if kb:
        for c in kb["scenes"]:
            c["img"] = url(d / c["img"]) if c["img"] else ""
    show = has and (status != "running" or act == "lang")
    files = []
    if show:
        for p in [mp4, *sorted(x for x in d.glob("*.mp4") if x != mp4 and not x.name.startswith("ban-truoc")), *sorted(d.glob("*.srt"))]:
            kind = "Phụ đề" if p.suffix == ".srt" else "Bản dọc" if re.search(r"doc|vertical", p.stem) and p != mp4 else "Phim"
            lg = lang_of(p)
            files.append(dict(label=kind, lang=lg, old=bool(lg) and p.stat().st_mtime < mp4.stat().st_mtime, name=f"{d.name}{'-' + lg if lg else ''}{'-doc' if kind == 'Bản dọc' else ''}{p.suffix}", url=url(p), mb=round(p.stat().st_size / 1e6, 1)))
    return dict(id=d.name, title=job.get("title") or page_title(d, job.get("topic")), status=status, start=job.get("start") or (mp4.stat().st_mtime if has else 0), steps=steps, note=note, files=files,
                job={k: job.get(k, "") for k in ("topic", "tpl", "secs", "ratio", "lang", "voice", "rate", "mood", "subs", "edit", "review")} if job else None, act=act, warn=warn, lost=lost, script=kb, about=job.get("about") or note,
                took=round(end["duration_ms"] / 1000) if end and end.get("duration_ms") and act in ("", "build") else 0,
                video=url(mp4) if show else "", poster=url(poster) if poster else "")


def films():
    r = [film(d) for d in FILMS.iterdir() if d.is_dir() and not d.name.startswith(("_", "."))]
    return sorted(filter(None, r), key=lambda f: -f["start"])


def clean_env():
    return {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "AI_AGENT", "CLAUDE_PID", "CLAUDE_EFFORT") and (not k.startswith("CLAUDE_CODE_") or k == "CLAUDE_CODE_OAUTH_TOKEN")}


def launch(d, job):
    prompt = (d / "job.prompt").read_text()
    with open(d / "job.jsonl", "wb") as out, open(d / "job.err", "wb") as err:
        p = subprocess.Popen([CLAUDE, "-p", "--output-format", "stream-json", "--verbose", "--permission-mode", "bypassPermissions", "--name", f"Phim: {d.name}"],
                             stdin=subprocess.PIPE, stdout=out, stderr=err, cwd=ROOT, env=clean_env(), start_new_session=True)
    procs[d.name] = p
    job.pop("queued", None); job.pop("stopped", None)
    job.update(start=time.time(), pid=p.pid, pstart=proc_start(p.pid)); save(d, job)
    try:
        p.stdin.write(prompt.encode()); p.stdin.close()
    except BrokenPipeError:
        pass  # claude thoát ngay: trạng thái lỗi đọc từ job.err


def pump():
    """Dựng lần lượt: mỗi lúc một phim, để máy không quá tải."""
    with lock:
        fs = films()
        if any(f["status"] == "running" for f in fs):
            return
        for f in reversed(fs):
            if f["status"] == "queued":
                return launch(FILMS / f["id"], load(FILMS / f["id"]))


def pump_forever():
    while True:
        try:
            pump()
        except Exception as e:
            print("Hàng đợi:", e, file=sys.stderr)
        time.sleep(2)


RULES = """- Đầu mỗi giai đoạn, viết một câu tiếng Việt ngắn, dễ hiểu nói bạn đang làm gì (người dùng xem câu này làm tiến độ).
- Thư mục phim: {d}. Mọi file của phim nằm trong đó; không sửa file nào khác trong kho hay trên máy. Không đăng hay tải phim lên đâu cả.
- Không sửa hay xoá job.json, job.jsonl, job.err, job.prompt, job.brief.
- Chạy mọi lệnh ở chế độ chờ (không để lệnh nền rồi kết thúc lượt): khi bạn dừng, phiên này đóng lại.
- Trước khi kết thúc: xem khung hình thật ở nhiều đoạn, kiểm tra chữ hiển thị đúng dấu và đủ ký tự, đo thời lượng và âm lượng bằng ffprobe/ffmpeg.
- Câu trả lời cuối: 2 đến 4 câu tiếng Việt cho người dùng, nói phim kể gì (hoặc đã sửa gì) và điều gì chưa kiểm tra được."""


def film_dir(b):
    d = FILMS / str(b.get("id"))
    if d.parent != FILMS or d.name.startswith(("_", ".")) or not d.is_dir():
        raise Bad("Không có phim này.", 404)
    return d


def create(b):
    if not CLAUDE:
        raise Bad("Chưa có Claude Code trên máy. Cài tại https://claude.com/claude-code, đăng nhập rồi mở lại kho.", 500)
    topic = str(b.get("topic") or "").strip()
    if not 3 <= len(topic) <= 4000:
        raise Bad("Hãy nhập ý tưởng phim (3 đến 4000 ký tự).")
    try:
        secs = int(b.get("secs"))
    except (TypeError, ValueError):
        raise Bad("Thời lượng không hợp lệ.")
    if not 10 <= secs <= 180:
        raise Bad("Thời lượng phải từ 10 đến 180 giây.")
    lang, voice, rate = b.get("lang"), b.get("voice"), RATES.get(str(b.get("rate")))
    if b.get("ratio") not in RATIOS or lang not in LANGS or not rate:
        raise Bad("Ngôn ngữ, tốc độ hoặc khổ hình không hợp lệ.")
    if voice != "khong" and (voice not in VOICES or not voice.startswith(lang + "-")):
        raise Bad("Giọng đọc không khớp ngôn ngữ.")
    speech = "không lời đọc, chỉ nhạc và chữ trên hình" if voice == "khong" else f"giọng edge-tts `{voice}`, tốc độ {rate}. Dùng đúng giọng này cho cả phim, không thay giọng khác (explainer-video: đặt `voice: \"{voice}\"` và `rate: \"{rate}\"` trong meta của ExplainerStage, cạnh `narration`)"
    tpl, mood = str(b.get("tpl") or ""), str(b.get("mood") or "")
    if tpl and tpl not in TPL or mood not in MOODS:
        raise Bad("Mẫu hoặc không khí phim không có trong kho.")
    with lock:
        base = slug = slugify(topic); n = 2
        while (FILMS / slug).exists():
            slug = f"{base}-{n}"; n += 1
        d = FILMS / slug; d.mkdir(parents=True)
        t = TPL.get(tpl)
        if not t:
            style = "Tự chọn mẫu hợp nhất trong kho (danh sách: templates.json, trường kind=style là mẫu phim trọn vẹn)."
        elif t["kind"] == "style":
            style = f"Dùng mẫu “{t['name']}” của {t['src']} tại {ROOT / t['path']}. Đọc hướng dẫn của mẫu và của repo chứa nó trước khi dựng."
        else:
            style = f"Lấy hiệu ứng “{t['name']}” của {t['src']} tại {ROOT / t['path']} làm điểm nhấn chính, tự chọn phong cách tổng thể hợp với nó."
        subs = "có phụ đề chạy trên hình, chữ lớn dễ đọc, nằm trong vùng an toàn" if b.get("subs") else "không gắn phụ đề lên hình"
        brief = f"""Ý tưởng của người dùng:
<y_tuong>
{topic}
</y_tuong>

- Thời lượng: khoảng {secs} giây.
- Khổ hình: {RATIOS[b['ratio']]}.
- Ngôn ngữ của phim: mã `{lang}`. Lời đọc, phụ đề, tên phim và mọi chữ trên hình đều bằng ngôn ngữ này, viết tự nhiên như người bản xứ, dù ý tưởng được viết bằng tiếng khác.
- Lời đọc: {speech}.
- Phụ đề: {subs}.
{f"- Không khí: {MOODS[mood]}." if mood else "- Không khí: tự chọn theo ý tưởng."}
- Phong cách: {style}"""
        (d / "job.brief").write_text(brief)
        job = dict(topic=topic, tpl=tpl, secs=secs, lang=lang, voice=voice, rate=b["rate"], ratio=b["ratio"], mood=mood, subs=bool(b.get("subs")), review=bool(b.get("review")))
        enqueue(d, job, "script" if job["review"] else "build", script_prompt(d) if job["review"] else build_prompt(d, job))
    pump()
    return dict(id=slug)


AUTO = "chạy tự động từ giao diện kho phim. Không có ai trả lời câu hỏi: tự quyết những gì còn thiếu, không dừng để hỏi hay xin duyệt."


def enqueue(d, job, act, prompt):
    (d / "job.prompt").write_text(prompt)
    job.update(act=act, start=time.time(), queued=True); job.pop("stopped", None); save(d, job)


def build_prompt(d, job, approved=False):
    vertical = f" và {d}/phim-doc.mp4" if job["ratio"] == "cahai" else ""
    ok = f"""
- Người dùng ĐÃ DUYỆT kịch bản {d}/kich-ban.json. Dùng nguyên văn trường `say` của từng cảnh (lời đọc, hoặc chữ trên hình nếu phim không lời), đúng thứ tự, và `title` làm tên phim. `show` là hình của cảnh. Nếu lời đọc dài hơn dự tính thì giãn cảnh, không cắt lời.
- Các ảnh phac-*.jpg là hướng hình đã được duyệt: giữ đúng phong cách, nhân vật, màu sắc đó và dùng tiếp mã nguồn phác đã có trong thư mục.""" if approved else ""
    return f"""Làm một phim hoàn chỉnh cho khán giả quốc tế, {AUTO}

{(d / "job.brief").read_text()}{ok}
- Tên phim đặt trong thẻ <title> của {d}/index.html.
- Nếu kể chuyện thật (lịch sử, khoa học, con số): kiểm chứng, không bịa; ghi nguồn vào {d}/CREDITS.
- Bắt buộc giao: {d}/phim.mp4 (H.264 + AAC){vertical}, {d}/poster.jpg (khung đẹp nhất, không phải khung đen), {d}/phim.srt nếu có lời đọc.
{RULES.format(d=d)}"""


def script_prompt(d, note=""):
    redo = f"""
Đã có một bản kịch bản ở {d}/kich-ban.json. Người dùng muốn đổi:
<yeu_cau>
{note}
</yeu_cau>
Sửa đúng điều đó, giữ phần còn lại, ghi đè kich-ban.json; chỉ phác lại ảnh nào không còn khớp.
""" if note else ""
    return f"""BƯỚC 1 của một phim cho khán giả quốc tế: chỉ viết kịch bản và phác hình để người dùng duyệt. CHƯA dựng phim, chưa thu giọng, chưa làm nhạc, không xuất mp4. Phiên này {AUTO}

{(d / "job.brief").read_text()}
{redo}
Giao đúng hai thứ, càng gọn càng tốt (người dùng đang chờ và trả tiền theo lượng dùng):
1. {d}/kich-ban.json, JSON hợp lệ theo mẫu:
{{"title": "tên phim, bằng ngôn ngữ của phim", "idea": "một, hai câu tiếng Việt: phim kể gì, vì sao người xem ở lại", "scenes": [{{"secs": 5, "say": "lời đọc nguyên văn bằng ngôn ngữ của phim (phim không lời: chữ hiện trên hình)", "vi": "nghĩa tiếng Việt của say", "show": "tiếng Việt: người xem thấy gì trong cảnh này", "img": "phac-1.jpg hoặc bỏ trống"}}]}}
   Từ 3 đến 12 cảnh, tổng `secs` khớp thời lượng, lời đọc vừa với tốc độ nói thật. Câu đầu phải giữ được người xem, câu cuối phải đọng lại. Chuyện thật thì kiểm chứng trước khi viết, ghi nguồn vào {d}/CREDITS.
2. Ba ảnh phác phac-1.jpg, phac-2.jpg, phac-3.jpg trong {d} (cạnh dài 1280, đúng khổ chính của phim) cho ba cảnh quan trọng nhất, dựng bằng chính mẫu và phong cách sẽ dùng trong phim. Chỉ cần đủ để thấy phong cách, màu, nhân vật và bố cục, chưa cần hoàn thiện. Giữ mã nguồn trong thư mục để bước dựng dùng tiếp.
{RULES.format(d=d)}"""


def ready(b, *status):
    """→ (thư mục, phim) nếu phim đang ở một trong các trạng thái này. Gọi khi đã giữ lock."""
    d = film_dir(b); f = film(d)
    if not f or f["status"] not in status:
        raise Bad("Phim không ở bước này nữa. Tải lại trang để xem trạng thái mới.", 409)
    return d, f


def text(v, n=4000):
    v = str(v or "").strip()
    if not 3 <= len(v) <= n:
        raise Bad(f"Hãy viết điều bạn muốn sửa (3 đến {n} ký tự).")
    return v


def approve(b):
    with lock:
        d, f = ready(b, "review")
        k = json.loads((d / "kich-ban.json").read_text())
        says, title = b.get("says"), str(b.get("title") or "").strip()
        if not isinstance(says, list) or len(says) != len(k["scenes"]) or not all(isinstance(x, str) and len(x) <= 1500 for x in says) or not 1 <= len(title) <= 200:
            raise Bad("Kịch bản gửi lên không hợp lệ. Tải lại trang rồi thử lại.")
        if not any(x.strip() for x in says):
            raise Bad("Kịch bản đang trống.")
        k["title"] = title
        for c, x in zip(k["scenes"], says):
            if x.strip() != str(c.get("say") or "").strip():
                c["say"] = x.strip(); c.pop("vi", None)  # bản dịch cũ không còn đúng
        (d / "kich-ban.json").write_text(json.dumps(k, ensure_ascii=False, indent=1))
        job = load(d)
        enqueue(d, job, "build", build_prompt(d, job, approved=True))
    pump()
    return dict(id=d.name)


def rewrite(b):
    note = text(b.get("note"))
    with lock:
        d, f = ready(b, "review")
        enqueue(d, load(d), "script", script_prompt(d, note))
    pump()
    return dict(id=d.name)


def langs(b):
    want = b.get("langs")
    if not isinstance(want, list) or not 1 <= len(want) <= 5 or not all(isinstance(x, dict) for x in want):
        raise Bad("Chọn từ 1 đến 5 ngôn ngữ.")
    want = [dict(lang=x.get("lang"), voice=x.get("voice")) for x in want]
    if len({x["lang"] for x in want}) != len(want):
        raise Bad("Có ngôn ngữ bị chọn hai lần.")
    for x in want:
        if x["lang"] not in LANGS or x["voice"] != "khong" and (x["voice"] not in VOICES or not x["voice"].startswith(x["lang"] + "-")):
            raise Bad("Giọng đọc không khớp ngôn ngữ.")
    with lock:
        d, f = ready(b, "done", "stopped", "error")
        job = load(d)
        if not f["video"]:
            raise Bad("Phim này chưa có bản nào để thêm ngôn ngữ.")
        if any(x["lang"] == job.get("lang") for x in want):
            raise Bad("Phim đã có sẵn ngôn ngữ này.")
        src = d / Path(urlsplit(f["video"]).path).name
        rate = RATES.get(job.get("rate"), "+0%")
        tall = any(x["label"] == "Bản dọc" and not x["lang"] for x in f["files"])
        rows = "\n".join(f"  - `{x['lang']}`: " + (f"giọng edge-tts `{x['voice']}`, tốc độ {rate}" if x["voice"] != "khong" else "không lời đọc, chỉ đổi chữ") + f" → {d}/phim-{x['lang']}.mp4" + (f", {d}/phim-{x['lang']}-doc.mp4 (bản dọc)" if tall else "") + (f", {d}/phim-{x['lang']}.srt" if x["voice"] != "khong" else "") for x in want)
        prompt = f"""Thêm bản ngôn ngữ khác cho một phim đã xong, {AUTO}

- Phim gốc: {src}. Đọc kịch bản, timeline, mã nguồn và lệnh dựng trong thư mục phim trước.
- Các bản cần làm:
{rows}
- Giữ nguyên hình, chuyển động, nhạc và hiệu ứng. Chỉ thay lời đọc, phụ đề, và mọi chữ trên hình (kể cả tên phim, nhãn bản đồ, số và đơn vị đo).
- Dịch để người bản xứ thấy tự nhiên, giữ nhịp kể và cú chốt, không dịch từng chữ. Tên riêng dùng cách viết quen thuộc của ngôn ngữ đó. Lời dịch nên dài gần bằng lời gốc; nếu dài hơn thì giãn cảnh theo lời, không ép giọng đọc nhanh.
- Phông chữ phải có đủ ký tự của ngôn ngữ đó (Hindi, Ả Rập, Nhật, Hàn, Trung, Thái…); tiếng viết từ phải sang trái thì sắp chữ đúng chiều.
- KHÔNG đổi, ghi đè hay dựng lại phim gốc và phụ đề gốc. Cần sửa mã thì thêm tham số ngôn ngữ hoặc chép sang {d}/ngon-ngu/, sao cho lệnh dựng cũ vẫn ra đúng phim gốc.
{RULES.format(d=d)}"""
        job["about"] = f["about"]; job["langs"] = want
        enqueue(d, job, "lang", prompt)
    pump()
    return dict(id=d.name)


def edit(b):
    d, note = film_dir(b), text(b.get("note"))
    with lock:
        f = film(d)
        if not f or not f["video"]:
            raise Bad("Phim này chưa có bản nào để sửa.")
        if f["status"] in ("running", "queued"):
            raise Bad("Phim đang được dựng. Chờ xong rồi sửa tiếp.", 409)
        src = d / Path(urlsplit(f["video"]).path).name
        shutil.copy2(src, d / "ban-truoc.mp4")  # để lấy lại nếu bản sửa không ưng
        job = load(d)
        prompt = f"""Sửa một phim đã có, chạy tự động từ giao diện kho phim. Không có ai trả lời câu hỏi: tự quyết, không dừng để hỏi.

Yêu cầu sửa của người dùng:
<yeu_cau>
{note}
</yeu_cau>

- Phim hiện tại: {src}. Đọc mã nguồn, kịch bản và lệnh dựng (build.sh, index.html, timeline…) trong thư mục phim trước. Chỉ sửa đúng điều được yêu cầu, giữ nguyên phần còn lại.
- Giao bản mới đè lên {d}/phim.mp4; nếu thư mục có bản dọc thì dựng lại cả bản dọc với đúng tên cũ. Cập nhật poster.jpg và phụ đề nếu nội dung đổi. Không xoá ban-truoc.mp4. Các bản ngôn ngữ khác (phim-<mã>.mp4) để nguyên.
{RULES.format(d=d)}"""
        job.update(edit=note, about=f["about"])
        enqueue(d, job, "edit", prompt)
    pump()
    return dict(id=d.name)


def undo(b):
    d = film_dir(b)
    with lock:
        f = film(d)
        if f["status"] in ("running", "queued") or not (d / "ban-truoc.mp4").exists():
            raise Bad("Không có bản trước để lấy lại.", 409)
        tmp = d / "doi.tmp"  # đổi chỗ hai bản, bấm lần nữa là quay lại
        (d / "phim.mp4").replace(tmp); (d / "ban-truoc.mp4").replace(d / "phim.mp4"); tmp.replace(d / "ban-truoc.mp4")
        os.utime(d / "phim.mp4")
    return dict(ok=True)


def trash(b):
    d = film_dir(b)
    with lock:
        if film(d) and film(d)["status"] == "running":
            raise Bad("Phim đang dựng. Bấm Dừng trước đã.", 409)
        bin_ = FILMS / "_thung-rac"; bin_.mkdir(exist_ok=True)
        d.rename(bin_ / f"{d.name}-{int(time.time())}")
    return dict(ok=True)


def open_dir(b):
    subprocess.Popen([OPEN, str(film_dir(b))], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    return dict(ok=True)


def preview(b):
    v, rate = b.get("voice"), RATES.get(str(b.get("rate")))
    if v not in VOICES or not rate:
        raise Bad("Không có giọng này.")
    f = ROOT / ".cache/preview" / f"{v}{rate}.mp3"
    if not f.exists():
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_suffix(f".{threading.get_ident()}.tmp")
        r = subprocess.run([ROOT / ".venv/bin/edge-tts", "--voice", v, f"--rate={rate}", "--text", SAMPLES.get(v.split("-")[0], "1, 2, 3, 4, 5, 6, 7, 8, 9, 10."), "--write-media", tmp], capture_output=True, timeout=30)
        if r.returncode or not tmp.exists() or tmp.stat().st_size < 500:
            tmp.unlink(missing_ok=True)
            raise Bad("Chưa tạo được giọng mẫu. Kiểm tra kết nối mạng rồi thử lại.", 502)
        tmp.replace(f)
    return dict(url="/" + str(f.relative_to(ROOT)))


def stop(b):
    d = film_dir(b)
    with lock:
        job = load(d)
        if job.get("queued"):
            job.pop("queued"); job["stopped"] = True; save(d, job)
        elif job and alive(d, job):
            job["stopped"] = True; save(d, job)
            os.killpg(job["pid"], signal.SIGTERM)
    return dict(ok=True)


# —— cắt clip: chỉ chuyển tiếp vài lệnh cần thiết sang ClipForge, không mở phần tài khoản và đăng bài của nó ——
def cf(path, body=None, method=None, timeout=20):
    req = urllib.request.Request(f"http://127.0.0.1:{CF_PORT}{path}", None if body is None else json.dumps(body).encode(), {"Content-Type": "application/json"}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        try:
            msg = json.load(e)["detail"]
        except (ValueError, KeyError, TypeError):
            msg = ""
        raise Bad(msg if isinstance(msg, str) and msg else "Máy cắt clip báo lỗi.", 502 if e.code >= 500 else e.code)
    except TimeoutError:
        raise Bad("Nguồn video phản hồi quá chậm. Video có thể vẫn được nhận, hãy xem danh sách bên dưới trước khi gửi lại.", 504)
    except OSError:
        raise Bad("Máy cắt clip chưa chạy. Chờ vài giây rồi thử lại.", 503)


def clip_start(b):
    with cf_lock:
        try:
            cf("/api/jobs?size=1", timeout=5)
            return dict(up=True)
        except Bad as e:
            if e.code != 503:
                return dict(up=True)
        py = CF / ".venv/bin/python"
        if not any(CF.glob(".venv/lib/python*/site-packages/uvicorn")):
            raise Bad("Chưa cài máy cắt clip. Mở terminal trong thư mục kho rồi chạy: ./cai-dat.sh --cat-clip (xong trang này tự chạy).", 503)
        if procs.get("_clip") and procs["_clip"].poll() is None:
            return dict(up=False)
        if "_clip" in procs and time.time() - procs["_clip"].t0 < 60:
            raise Bad("Máy cắt clip không khởi động được. Xem clips/may.log.", 500)
        CLIPS.mkdir(exist_ok=True)
        gpu = ":".join(map(str, CF.glob(".venv/lib/python*/site-packages/nvidia/*/lib")))  # Whisper cần thư viện CUDA này để chạy bằng card đồ hoạ
        env = {**clean_env(), "CLIPFORGE_DATA": str(CLIPS), "CLIPFORGE_PORT": str(CF_PORT), "CLIPFORGE_MIN_SCORE": "70", "CLIPFORGE_CLAUDE": CLAUDE or "claude", "LD_LIBRARY_PATH": gpu}
        with open(CLIPS / "may.log", "ab") as log:
            procs["_clip"] = subprocess.Popen([py, ROOT / "engines/clipforge_chay.py"], stdin=subprocess.DEVNULL, stdout=log, stderr=log, cwd=CF, env=env, start_new_session=True)
        procs["_clip"].t0 = time.time()
    return dict(up=False)


def clip_list():
    try:
        jobs = [cf("/api/jobs/" + j["id"]) for j in cf("/api/jobs?size=50")["items"]]
    except Bad as e:
        if e.code == 503:
            return dict(up=False, styles=CF_STYLES, jobs=[])
        raise

    def media(c, suffix):
        f = Path(c["file"]).with_suffix(suffix) if c.get("file") else None
        return f"/{f.relative_to(ROOT)}?{int(f.stat().st_mtime)}" if f and f.is_relative_to(ROOT) and f.exists() else ""
    keep = lambda o, *ks: {k: o.get(k) for k in ks}
    return dict(up=True, styles=CF_STYLES, jobs=[dict(keep(j, "id", "title", "channel", "url", "status", "step", "progress", "error", "created", "start", "end", "duration"),
                clips=[dict(keep(c, "id", "title", "score", "reason", "caption", "status", "error", "start", "end"), video=media(c, ".mp4"), poster=media(c, ".jpg")) for c in j["clips"]]) for j in jobs])


def clip_create(b):
    src = str(b.get("src") or "").strip().strip("'\"").replace("\0", "")
    if not re.match(r"https?://[^\s/]+\.[^\s]+$", src):  # yt-dlp nhận cả tham số lệnh, nên chỉ cho link web hoặc file video có thật
        f = Path(src).expanduser()
        if not f.is_absolute() or f.suffix.lower() not in VIDEO or not f.is_file():
            raise Bad("Hãy dán link video (bắt đầu bằng https://) hoặc chọn một file video trên máy.")
        src = str(f)
    try:
        n, start = int(b.get("clips")), float(b.get("start") or 0)
    except (TypeError, ValueError):
        raise Bad("Số clip hoặc phút bắt đầu không hợp lệ.")
    if not 1 <= n <= 12 or not 0 <= start < 86400 or b.get("length") not in CF_LENGTHS or b.get("style") not in CF_STYLES or b.get("cap") not in LANGS | {""}:
        raise Bad("Thiết lập cắt clip không hợp lệ.")
    if shutil.disk_usage(ROOT).free < 5e9:
        raise Bad("Ổ đĩa còn dưới 5 GB. Dọn bớt rồi thử lại.", 507)
    vid = lambda u: re.sub(r"^https?://(www\.|m\.)?(youtu\.be/|youtube\.com/watch\?v=)([\w-]{11}).*", r"yt:\3", u)
    if any(j["status"] in ("queued", "running") and vid(j["url"]) == vid(src) and j["start"] == start for j in cf("/api/jobs?size=50")["items"]):
        raise Bad("Video này đang được cắt rồi, xem tiến độ bên dưới.", 409)
    # drive và voiceover mặc định bật trong ClipForge: một cái gửi clip lên Google Drive, một cái cần bộ giọng riêng của tác giả
    j = cf("/api/jobs", dict(url=src, max_clips=n, start=start, length=b["length"], style=b["style"], cap_lang=b["cap"], drive=False, voiceover=False), timeout=120)
    return dict(id=j["id"])


def clip_id(b):
    if not re.fullmatch(r"job_[0-9a-f]{12}", str(b.get("id"))):
        raise Bad("Không có video này.", 404)
    return b["id"]


def clip_stop(b):
    cf(f"/api/jobs/{clip_id(b)}/cancel", {})
    return dict(ok=True)


def clip_retry(b):
    cf(f"/api/jobs/{clip_id(b)}/retry", {})
    return dict(ok=True)


def clip_delete(b):
    i = clip_id(b)
    src = Path(cf("/api/jobs/" + i)["url"])
    cf("/api/jobs/" + i, method="DELETE")
    if src.parent == CLIPS / "uploads" and not any(j["url"] == str(src) for j in cf("/api/jobs?size=100")["items"]):
        src.unlink(missing_ok=True)  # chỉ xoá bản sao do trang này tải lên, không đụng file gốc của người dùng
    return dict(ok=True)


def clip_open(b):
    d = CLIPS / "jobs" / clip_id(b) / "clips"
    if not d.is_dir():
        raise Bad("Video này chưa có clip nào.", 404)
    subprocess.Popen([OPEN, str(d)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    return dict(ok=True)


def clip_upload(h, n):
    name = Path(parse_qs(urlsplit(h.path).query).get("name", [""])[0]).name
    if Path(name).suffix.lower() not in VIDEO or n <= 0:
        raise Bad("Chỉ nhận file video (mp4, mov, mkv, webm, m4v, avi).")
    if shutil.disk_usage(ROOT).free < n + 5e9:
        raise Bad("Ổ đĩa không đủ chỗ cho file này.", 507)
    d = CLIPS / "uploads"; d.mkdir(parents=True, exist_ok=True)
    f = d / f"{int(time.time())}-{slugify(Path(name).stem)}{Path(name).suffix.lower()}"
    tmp = d / f"{f.name}.{threading.get_ident()}.part"
    try:
        with open(tmp, "wb") as out:
            while n > 0 and (chunk := h.rfile.read(min(n, 1 << 20))):
                out.write(chunk); n -= len(chunk)
        if n:
            raise Bad("File tải lên bị đứt giữa chừng.")
        tmp.replace(f)
    finally:
        tmp.unlink(missing_ok=True)
    return dict(src=str(f))


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a): pass

    def send(self, code, body, ctype="application/json"):
        body = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store"); self.send_header("X-Frame-Options", "DENY")
        self.end_headers(); self.wfile.write(body)

    def local(self):  # chặn trang web khác mượn trình duyệt để gọi vào đây (DNS rebinding)
        return self.headers.get("Host") in (f"127.0.0.1:{PORT}", f"localhost:{PORT}")

    def do_GET(self):
        if not self.local():
            return self.send(403, dict(error="Chỉ mở được từ máy này."))
        path = unquote(urlsplit(self.path).path)
        if path == "/":
            return self.send(200, (ROOT / "ui.html").read_bytes(), "text/html; charset=utf-8")
        if path == "/templates.json":
            return self.send(200, [{k: v for k, v in t.items() if k != "skill"} for t in TPL.values()])
        if path == "/voices.json":
            return self.send(200, list(VOICES.values()))
        if path == "/api/films":
            return self.send(200, films())
        if path == "/api/clip":
            try:
                return self.send(200, clip_list())
            except Bad as e:
                return self.send(e.code, dict(error=str(e)))
        f = (ROOT / path.replace("\0", "").lstrip("/")).resolve()
        if not f.is_relative_to(ROOT) or f.suffix.lower() not in MEDIA or not f.is_file():
            return self.send(404, dict(error="Không có file này."))
        size = f.stat().st_size; a, z, code = 0, size - 1, 200
        m = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
        if m and int(m[1]) < size:  # cần cho việc tua video
            a, z, code = int(m[1]), min(int(m[2] or z), z), 206
        self.send_response(code)
        self.send_header("Content-Type", mimetypes.guess_type(f.name)[0] or "application/octet-stream")
        self.send_header("Accept-Ranges", "bytes"); self.send_header("Cache-Control", "max-age=86400"); self.send_header("Content-Length", str(max(0, z - a + 1)))
        if code == 206:
            self.send_header("Content-Range", f"bytes {a}-{z}/{size}")
        self.end_headers()
        try:
            with open(f, "rb") as fh:
                fh.seek(a); left = z - a + 1
                while left > 0 and (chunk := fh.read(min(left, 1 << 18))):
                    self.wfile.write(chunk); left -= len(chunk)
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True

    def do_POST(self):
        self.close_connection = True
        if not self.local() or self.headers.get("Origin") != f"http://{self.headers.get('Host')}":
            return self.send(403, dict(error="Chỉ gọi được từ trang kho phim."))
        fn = {"/api/create": create, "/api/edit": edit, "/api/approve": approve, "/api/rewrite": rewrite, "/api/langs": langs, "/api/undo": undo, "/api/stop": stop, "/api/trash": trash, "/api/open": open_dir, "/api/preview": preview,
              "/api/clip/start": clip_start, "/api/clip/create": clip_create, "/api/clip/stop": clip_stop, "/api/clip/retry": clip_retry, "/api/clip/delete": clip_delete, "/api/clip/open": clip_open}.get(self.path)
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if self.path.startswith("/api/clip/upload?"):
                return self.send(200, clip_upload(self, n))
            if not fn or not 0 < n < 100_000:
                raise Bad("Yêu cầu không hợp lệ.")
            b = json.loads(self.rfile.read(n))
            if not isinstance(b, dict):
                raise Bad("Yêu cầu không hợp lệ.")
            self.send(200, fn(b))
        except Bad as e:
            self.send(e.code, dict(error=str(e)))
        except subprocess.TimeoutExpired:
            self.send(504, dict(error="Dịch vụ giọng đọc phản hồi quá chậm. Thử lại sau."))
        except ValueError:
            self.send(400, dict(error="Yêu cầu không hợp lệ."))


if __name__ == "__main__":
    FILMS.mkdir(exist_ok=True)
    url = f"http://127.0.0.1:{PORT}/"
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", PORT), H)
    except OSError:
        print("Cổng", PORT, "đang được dùng, có thể kho phim đã chạy sẵn:", url); srv = None
    if "--no-open" not in sys.argv:
        webbrowser.open(url)
    if srv:
        threading.Thread(target=pump_forever, daemon=True).start()
        print("Kho phim:", url, "(Ctrl+C để tắt)")
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass
