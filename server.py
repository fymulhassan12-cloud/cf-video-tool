import os, base64, json, subprocess, tempfile, textwrap, re, asyncio, uuid
from aiohttp import web, ClientSession, ClientTimeout
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import imageio_ffmpeg
from gtts import gTTS

ACCOUNT_ID = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "").strip()
API_TOKEN = os.environ.get("CLOUDFLARE_API_TOKEN", "").strip()
ACCESS_PASSWORD = os.environ.get("ACCESS_PASSWORD", "").strip()
MODEL = os.environ.get("CF_IMAGE_MODEL", "@cf/black-forest-labs/flux-1-schnell").strip()
PORT = int(os.environ.get("PORT", "8080"))
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
FONT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "font.ttf")

STYLES = {
    "mathstick": "flat 2D cartoon, same cute white round-head stick figure character with red scarf around neck, simple clean lines, green blackboard classroom background, single character only, full body visible, centered, lots of empty space around, no text, no numbers, no letters, ",
    "cartoon": "colorful 2D cartoon explainer animation style, flat design, bright colors, ",
    "realistic": "photorealistic, cinematic lighting, high detail, ",
    "anime": "anime style illustration, vibrant colors, ",
}

HTML = """<!DOCTYPE html><html lang="bn"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ভিডিও বানাও — নিজের AI টুল</title>
<style>
body{font-family:system-ui,sans-serif;background:#0f172a;color:#e2e8f0;margin:0;padding:16px}
.box{max-width:640px;margin:auto}h1{font-size:22px;text-align:center}
textarea,input,select{width:100%;padding:12px;border-radius:10px;border:1px solid #334155;background:#1e293b;color:#fff;font-size:16px;box-sizing:border-box;margin:6px 0}
button{width:100%;padding:14px;border:0;border-radius:10px;background:#0e7a6b;color:#fff;font-size:17px;font-weight:bold;cursor:pointer}
button:disabled{opacity:.5}label{font-size:14px;color:#94a3b8}
#msg{text-align:center;min-height:22px;color:#fbbf24}
video{width:100%;border-radius:12px;margin-top:14px;display:none}
a.dl{display:none;text-align:center;margin-top:10px;color:#5eead4;font-weight:bold;font-size:17px}
small{color:#94a3b8}
</style></head><body><div class="box">
<h1>🎬 ভিডিও বানাও</h1>
<label>স্টাইল</label>
<select id="style">
<option value="mathstick">Mathstick স্টিক ফিগার</option>
<option value="cartoon">কার্টুন এক্সপ্লেইনার</option>
<option value="realistic">রিয়েলিস্টিক</option>
<option value="anime">অ্যানিমে</option>
</select>
<label>সাইজ</label>
<select id="size">
<option value="720x1280">লম্বা 720×1280 (রিল/শর্টস/টিকটক)</option>
<option value="1280x720">চওড়া 1280×720 (ইউটিউব)</option>
<option value="1080x1080">বর্গাকার 1080×1080 (ফেসবুক পোস্ট)</option>
</select>
<label>স্ক্রিপ্ট — প্রতি লাইনে একটা সিন। বাংলা লাইনটা ভয়েস+সাবটাইটেল হবে। চাইলে | দিয়ে ইংরেজিতে ছবির বর্ণনা দাও</label>
<textarea id="script" rows="7" placeholder="আজ আমরা শিখবো ৯ এর গুণের জাদু | stick figure teacher pointing at number 9 on blackboard
৯ গুণ ৩ সমান ২৭ | number 9 times 3 equals 27 written on board
লক্ষ্য করো, ২ আর ৭ যোগ করলে হয় ৯ | digits 2 and 7 adding up to 9"></textarea>
<small>ভয়েস অটো বাংলা হবে। সর্বোচ্চ ১০ সিন।</small>
<input id="pw" type="password" placeholder="পাসওয়ার্ড (যদি সেট করা থাকে)">
<button id="btn" onclick="gen()">🎬 ভিডিও বানাও</button>
<p id="msg"></p>
<video id="out" controls></video>
<a class="dl" id="dl" download="my-video.mp4">⬇️ ভিডিও ডাউনলোড করো</a>
</div>
<script>
async function gen(){
 const btn=document.getElementById('btn'),msg=document.getElementById('msg');
 const script=document.getElementById('script').value.trim();
 if(!script){msg.textContent='আগে স্ক্রিপ্ট লেখো';return}
 const [w,h]=document.getElementById('size').value.split('x').map(Number);
 btn.disabled=true;msg.textContent='বানাচ্ছি... সিন অনুযায়ী ১-৩ মিনিট লাগতে পারে ⏳ পেজ বন্ধ করো না';
 try{
  const r=await fetch('/make-video',{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({script,style:document.getElementById('style').value,width:w,height:h,
   password:document.getElementById('pw').value})});
  if(!r.ok){const d=await r.json().catch(()=>({}));throw new Error(d.error||('সমস্যা হয়েছে, কোড '+r.status))}
  const {job}=await r.json();
  let blob=null;
  for(let i=0;i<120;i++){
   await new Promise(res=>setTimeout(res,5000));
   const jr=await fetch('/job/'+job).catch(()=>null);
   if(!jr||!jr.ok) continue;
   const jd=await jr.json();
   if(jd.status==='error') throw new Error(jd.error||'সমস্যা হয়েছে');
   if(jd.status==='done'){const dr=await fetch('/download/'+job);blob=await dr.blob();break}
   msg.textContent='বানাচ্ছি... '+(jd.progress||'')+' ⏳ পেজ বন্ধ করো না';
  }
  if(!blob) throw new Error('সময় বেশি লাগছে, আবার চেষ্টা করো');
  const url=URL.createObjectURL(blob);
  const v=document.getElementById('out');v.src=url;v.style.display='block';
  const dl=document.getElementById('dl');dl.href=url;dl.style.display='block';
  msg.textContent='হয়ে গেছে ✅';
 }catch(e){msg.textContent='❌ '+e.message}
 btn.disabled=false;
}
</script></body></html>"""


async def index(request):
    return web.Response(text=HTML, content_type="text/html")


async def health(request):
    return web.json_response({"ok": True, "configured": bool(ACCOUNT_ID and API_TOKEN)})


async def cf_image(session, prompt, width, height):
    url = f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT_ID}/ai/run/{MODEL}"
    payload = {"prompt": prompt[:900]}
    headers = {"Authorization": f"Bearer {API_TOKEN}", "Content-Type": "application/json"}
    async with session.post(url, json=payload, headers=headers) as r:
        body = await r.read()
        if r.status != 200:
            raise RuntimeError(f"Cloudflare error {r.status}")
        if "application/json" in r.headers.get("Content-Type", ""):
            img = (json.loads(body).get("result") or {}).get("image")
            if not img:
                raise RuntimeError("ছবি পাওয়া যায়নি")
            return base64.b64decode(img)
        return body


def placeholder_image(width, height, idx):
    colors = [(14, 122, 107), (27, 42, 74), (124, 58, 237), (190, 24, 93), (217, 119, 6)]
    img = Image.new("RGB", (width, height), colors[idx % len(colors)])
    return img


def wrap_bn(text, font, max_w, draw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if draw.textlength(trial, font=font) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur); cur = w
    if cur:
        lines.append(cur)
    return lines[:3]


def scene_frame(img_bytes, subtitle, width, height, idx):
    if img_bytes:
        from io import BytesIO
        img = Image.open(BytesIO(img_bytes)).convert("RGB")
    else:
        img = placeholder_image(width, height, idx)
    # gradient background
    palettes = [((10, 60, 50), (6, 24, 38)), ((27, 42, 90), (10, 16, 40)),
                ((70, 20, 90), (24, 8, 44)), ((110, 30, 40), (40, 10, 26)),
                ((120, 70, 10), (44, 26, 6))]
    top, bottom = palettes[idx % len(palettes)]
    frame = Image.new("RGB", (width, height))
    d0 = ImageDraw.Draw(frame)
    for yy in range(height):
        t = yy / max(1, height - 1)
        d0.line([(0, yy), (width, yy)],
                fill=tuple(int(top[c] + (bottom[c] - top[c]) * t) for c in range(3)))
    # image card with rounded corners
    margin = int(width * 0.06)
    card_w = width - margin * 2
    card_h = int(card_w * img.height / img.width)
    max_card_h = int(height * 0.52)
    if card_h > max_card_h:
        card_h = max_card_h
        card_w = int(card_h * img.width / img.height)
    card = img.resize((card_w, card_h))
    mask = Image.new("L", (card_w, card_h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, card_w, card_h], radius=36, fill=255)
    card_x = (width - card_w) // 2
    card_y = int(height * 0.20)
    shadow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle(
        [card_x, card_y + 14, card_x + card_w, card_y + card_h + 14], radius=36, fill=(0, 0, 0, 120))
    frame = Image.alpha_composite(frame.convert("RGBA"), shadow.filter(ImageFilter.GaussianBlur(18))).convert("RGB")
    frame.paste(card, (card_x, card_y), mask)
    draw = ImageDraw.Draw(frame, "RGBA")
    # scene number badge
    badge_r = int(width * 0.045)
    bx, by = margin, int(height * 0.045)
    draw.ellipse([bx, by, bx + badge_r * 2, by + badge_r * 2], fill=(14, 122, 107, 255))
    try:
        badge_font = ImageFont.truetype(FONT_PATH, int(badge_r * 1.1))
    except Exception:
        badge_font = ImageFont.load_default()
    num = str(idx + 1)
    tw = draw.textlength(num, font=badge_font)
    draw.text((bx + badge_r - tw / 2, by + badge_r * 0.32), num, font=badge_font, fill=(255, 255, 255))
    # big title text under card
    title_size = max(34, width // 15)
    try:
        title_font = ImageFont.truetype(FONT_PATH, title_size)
    except Exception:
        title_font = ImageFont.load_default()
    lines = wrap_bn(subtitle, title_font, width - 80, draw)
    line_h = title_size + 16
    ty = card_y + card_h + int(height * 0.045)
    for line in lines:
        tw = draw.textlength(line, font=title_font)
        draw.text(((width - tw) / 2 + 2, ty + 2), line, font=title_font, fill=(0, 0, 0, 160))
        draw.text(((width - tw) / 2, ty), line, font=title_font, fill=(255, 255, 255))
        ty += line_h
    # brand line at bottom
    try:
        brand_font = ImageFont.truetype(FONT_PATH, max(22, width // 28))
    except Exception:
        brand_font = ImageFont.load_default()
    brand = "ম্যাথস্টিক বিডি"
    tw = draw.textlength(brand, font=brand_font)
    draw.text(((width - tw) / 2, height - int(height * 0.055)), brand,
              font=brand_font, fill=(94, 234, 212))
    return frame


def audio_duration(path):
    out = subprocess.run([FFMPEG, "-i", path], capture_output=True, text=True).stderr
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", out)
    if not m:
        return 3.0
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


JOBS = {}


async def build_video(request):
    try:
        data = await request.json()
    except Exception:
        return web.json_response({"error": "ভুল অনুরোধ"}, status=400)
    if ACCESS_PASSWORD and data.get("password", "") != ACCESS_PASSWORD:
        return web.json_response({"error": "পাসওয়ার্ড ভুল"}, status=403)
    script = str(data.get("script", "")).strip()
    lines = [l.strip() for l in script.splitlines() if l.strip()][:10]
    if not lines:
        return web.json_response({"error": "স্ক্রিপ্ট খালি"}, status=400)
    style = STYLES.get(data.get("style", "cartoon"), STYLES["cartoon"])
    width = int(data.get("width", 720)); height = int(data.get("height", 1280))

    scenes = []
    for line in lines:
        if "|" in line:
            bn, en = [p.strip() for p in line.split("|", 1)]
        else:
            bn, en = line, line
        scenes.append((bn, style + en))

    tmp = tempfile.mkdtemp()
    segments = []
    try:
        async with ClientSession(timeout=ClientTimeout(total=180)) as session:
            for i, (bn, prompt) in enumerate(scenes):
                img_bytes = None
                if ACCOUNT_ID and API_TOKEN:
                    img_bytes = await cf_image(session, prompt, width, height)
                frame = scene_frame(img_bytes, bn, width, height, i)
                frame_path = os.path.join(tmp, f"frame{i}.jpg")
                frame.save(frame_path, quality=90)
                # voice
                audio_path = os.path.join(tmp, f"voice{i}.mp3")
                try:
                    gTTS(text=bn, lang="bn").save(audio_path)
                    dur = max(2.0, audio_duration(audio_path) + 0.4)
                except Exception:
                    audio_path = None
                    dur = max(2.5, len(bn) / 12)
                seg_path = os.path.join(tmp, f"seg{i}.mp4")
                # zoom-in effect
                frames = int(dur * 12)
                moves = [
                    "zoompan=z='min(zoom+0.0022,1.14)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'",
                    f"zoompan=z='1.14':x='(iw-iw/zoom)*on/{max(1,frames)}':y='ih/2-(ih/zoom/2)'",
                    "zoompan=z='max(1.14-0.0022*on,1.0)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'",
                    f"zoompan=z='1.14':x='(iw-iw/zoom)*(1-on/{max(1,frames)})':y='ih/2-(ih/zoom/2)'",
                ]
                vf = f"scale={width}:{height},{moves[i % 4]}:d={frames}:s={width}x{height}:fps=12"
                vf = vf + (f",fade=t=in:st=0:d=0.35,fade=t=out:st={max(0.1, dur - 0.35):.2f}:d=0.35"
                           f",drawbox=x=0:y={height - 8}:w='iw*t/{dur:.2f}':h=8:color=0x5eead4@0.9:t=fill")
                cmd = [FFMPEG, "-y", "-loop", "1", "-i", frame_path]
                if audio_path:
                    cmd += ["-i", audio_path]
                else:
                    cmd += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]
                cmd += ["-f", "lavfi", "-i", "sine=frequency=262:sample_rate=44100",
                        "-f", "lavfi", "-i", "sine=frequency=392:sample_rate=44100",
                        "-filter_complex",
                        f"[0:v]{vf}[v];[2:a][3:a]amix=inputs=2:duration=first,volume=0.035[mus];"
                        f"[1:a][mus]amix=inputs=2:duration=first:dropout_transition=0[a]",
                        "-map", "[v]", "-map", "[a]",
                        "-t", str(dur), "-c:v", "libx264", "-preset", "ultrafast", "-crf", "26",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", seg_path]
                r = subprocess.run(cmd, capture_output=True, text=True)
                if r.returncode != 0:
                    raise RuntimeError("ভিডিও বানাতে সমস্যা: " + r.stderr[-300:])
                segments.append(seg_path)
        list_path = os.path.join(tmp, "list.txt")
        with open(list_path, "w") as f:
            for s in segments:
                f.write(f"file '{s}'\n")
        out_path = os.path.join(tmp, "final.mp4")
        r = subprocess.run([FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", list_path,
                            "-c", "copy", out_path], capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError("ভিডিও জোড়া দিতে সমস্যা")
        with open(out_path, "rb") as f:
            return f.read()
    except Exception as e:
        raise RuntimeError(str(e)[:300])


async def make_video(request):
    job_id = uuid.uuid4().hex[:12]
    JOBS[job_id] = {"status": "working", "progress": "শুরু হচ্ছে"}
    # read body once, then run in background with a fake request-like holder
    body = await request.read()
    class FakeReq:
        async def json(self):
            return json.loads(body)
    async def runner():
        try:
            data = await build_video(FakeReq())
            if isinstance(data, web.Response) and data.status != 200:
                JOBS[job_id] = {"status": "error", "error": json.loads(data.text).get("error", "সমস্যা হয়েছে")}
            else:
                JOBS[job_id] = {"status": "done", "data": data}
        except Exception as e:
            JOBS[job_id] = {"status": "error", "error": str(e)[:300]}
    asyncio.create_task(runner())
    return web.json_response({"job": job_id})


async def job_status(request):
    job = JOBS.get(request.match_info["job_id"])
    if not job:
        return web.json_response({"error": "পাওয়া যায়নি"}, status=404)
    return web.json_response({"status": job["status"], "progress": job.get("progress", ""),
                              "error": job.get("error", "")})


async def job_download(request):
    job = JOBS.get(request.match_info["job_id"])
    if not job or job["status"] != "done":
        return web.json_response({"error": "এখনো তৈরি হয়নি"}, status=404)
    return web.Response(body=job["data"], content_type="video/mp4",
                        headers={"Content-Disposition": "attachment; filename=my-video.mp4"})


app = web.Application(client_max_size=20 * 1024 * 1024)
app.router.add_get("/", index)
app.router.add_get("/health", health)
app.router.add_post("/make-video", make_video)
app.router.add_get("/job/{job_id}", job_status)
app.router.add_get("/download/{job_id}", job_download)

if __name__ == "__main__":
    web.run_app(app, port=PORT)
