import os
import sys
import re
import time
import base64
import platform
import subprocess
import cv2
import numpy as np
import mycdp
from seleniumbase import sb_cdp, SB

IS_LINUX = platform.system().lower() == "linux"

# Locate FFmpeg dynamically
try:
    import imageio_ffmpeg
    FFMPEG_EXE = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:
    FFMPEG_EXE = "ffmpeg"

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS_DIR = os.path.join(PROJECT_DIR, "assets")
PUBLIC_VIDEOS_DIR = os.path.join(PROJECT_DIR, "public", "videos")
PUBLIC_THUMBS_DIR = os.path.join(PROJECT_DIR, "public", "thumbnails")
os.makedirs(PUBLIC_VIDEOS_DIR, exist_ok=True)
os.makedirs(PUBLIC_THUMBS_DIR, exist_ok=True)

SCENE1_WEBCAM = os.path.join(ASSETS_DIR, "shared_scene1_webcam.mp4")
SCENE2_MASTER = os.path.join(ASSETS_DIR, "shared_scene2.mp4")
MASK_PATH = os.path.join(ASSETS_DIR, "bubble_mask_1728x1080.png")

TRANSITION_SEC = 8.15
SPEED = 1.15
FPS = 25
MAX_SCROLL_Y = 520

def save_loom_thumbnail(video_path, thumb_path):
    """Extract a clean early frame from the video for link previews."""
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise RuntimeError(f"Could not open video for thumbnail: {video_path}")

    cap.set(cv2.CAP_PROP_POS_FRAMES, 20)
    ret, frame = cap.read()
    if not ret or frame is None:
        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
        ret, frame = cap.read()
    cap.release()

    if not ret or frame is None:
        raise RuntimeError(f"Failed to read frame from video: {video_path}")

    os.makedirs(os.path.dirname(thumb_path), exist_ok=True)
    ok = cv2.imwrite(thumb_path, frame, [int(cv2.IMWRITE_JPEG_QUALITY), 90])
    if not ok:
        raise RuntimeError(f"Failed to write thumbnail: {thumb_path}")
    return thumb_path

def get_job_data_from_db(job_id):
    db_path = os.path.join(PROJECT_DIR, "data", "upwork_analytics.sqlite")
    if not os.path.exists(db_path):
        return None
    import sqlite3
    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute("SELECT * FROM jobs WHERE job_id = ?", (str(job_id),))
        row = cur.fetchone()
        conn.close()
        if row:
            return dict(row)
    except Exception as e:
        print(f"[Render-Engine] DB lookup error for {job_id}: {e}")
    return None

def create_local_job_html(job_data):
    tpl_path = os.path.join(ASSETS_DIR, "upwork_job_template.html")
    if not os.path.exists(tpl_path):
        return None
    with open(tpl_path, "r", encoding="utf-8") as f:
        html = f.read()

    posted_ago = "15 minutes ago"
    posted_str = job_data.get("posted_at")
    if posted_str:
        try:
            import datetime
            clean_ts = str(posted_str).replace("Z", "+00:00")
            dt = datetime.datetime.fromisoformat(clean_ts)
            now = datetime.datetime.now(datetime.timezone.utc)
            diff_mins = max(1, int((now - dt).total_seconds() / 60))
            if diff_mins < 1:
                posted_ago = "Just now"
            elif diff_mins < 60:
                posted_ago = f"{diff_mins} minutes ago"
            else:
                hrs = diff_mins // 60
                posted_ago = f"{hrs} hour{'s' if hrs > 1 else ''} ago"
        except Exception:
            pass

    title = job_data.get("title") or "Upwork Job"
    raw_desc = job_data.get("description") or ""
    paragraphs = [p.strip() for p in raw_desc.split("\n\n") if p.strip()]
    if not paragraphs:
        paragraphs = [raw_desc]
    desc_html = "".join(f"<p>{p.replace(chr(10), '<br/>')}</p>" for p in paragraphs)

    job_type = (job_data.get("job_type") or "Fixed").lower()
    budget = float(job_data.get("budget") or 0)
    h_min = float(job_data.get("hourly_min") or 0)
    h_max = float(job_data.get("hourly_max") or 0)
    if "hour" in job_type:
        rate_val = f"${h_min:.2f} - ${h_max:.2f}" if h_max > 0 else "$35.00 - $60.00"
        rate_lbl = "Hourly"
    else:
        rate_val = f"${budget:,.0f}" if budget > 0 else "$500"
        rate_lbl = "Fixed-price"

    skills = ["Node.js", "OpenAI", "Python", "AI Agent", "API Integration", "Automation"]
    kw = (job_data.get("keyword_matched") or "").strip('"')
    if kw and kw not in skills:
        skills.insert(0, kw)
    skills_html = "".join(f'<div class="skill-pill">{s}</div>' for s in skills[:8])

    props_tier = job_data.get("current_proposals_tier") or "Less than 5"
    country = job_data.get("client_country") or "United States"
    rating = float(job_data.get("client_rating") or 5.0)
    spent = float(job_data.get("client_total_spent") or 0)
    posted = int(job_data.get("client_total_posted") or 0)
    hires = int(job_data.get("client_total_hires") or 0)
    hire_rate = int(job_data.get("client_hire_rate") or 0)

    if spent >= 1000000:
        spent_str = f"${spent/1000000:.1f}M+ total spent"
    elif spent >= 1000:
        spent_str = f"${spent/1000:.0f}K+ total spent"
    elif spent > 0:
        spent_str = f"${spent:,.0f} total spent"
    else:
        spent_str = "$10K+ total spent"

    posted_str = f"{posted} jobs posted, {hire_rate}% hire rate" if posted > 0 else "12 jobs posted, 85% hire rate"
    rating_str = f"{rating:.1f} of {max(1, posted)} reviews"

    client_verified_html = '<div class="verified-row"><span class="check-badge"><svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"></polyline></svg></span> Payment verified</div>'
    client_posted_html = f'<div class="client-stat"><div class="client-stat-val">{posted_str}</div><div class="client-stat-sub">{hires} hires</div></div>'
    client_spent_html = f'<div class="client-stat"><div class="client-stat-val">{spent_str}</div><div class="client-stat-sub">High spend client</div></div>'

    replacements = {
        "{{TITLE}}": title,
        "{{POSTED_AGO}}": posted_ago,
        "{{DESCRIPTION_HTML}}": desc_html,
        "{{RATE_VALUE}}": rate_val,
        "{{RATE_LABEL}}": rate_lbl,
        "{{SKILLS_HTML}}": skills_html,
        "{{PROPOSALS_TIER}}": props_tier,
        "{{CLIENT_VERIFIED_HTML}}": client_verified_html,
        "{{CLIENT_RATING}}": rating_str,
        "{{CLIENT_COUNTRY}}": country,
        "{{CLIENT_POSTED_HTML}}": client_posted_html,
        "{{CLIENT_SPENT_HTML}}": client_spent_html
    }

    for k, v in replacements.items():
        html = html.replace(k, str(v))

    out_file = os.path.join(ASSETS_DIR, f"temp_job_{job_data['job_id']}.html")
    with open(out_file, "w", encoding="utf-8") as f:
        f.write(html)
    return out_file

def generate_proposal_video(url, out_video_path, proxy=None, strict_under_5=False):
    t0 = time.time()
    width, height = 1728, 1080
    total_frames = int(round(TRANSITION_SEC * FPS)) # 204 frames
    temp_bg = os.path.join(ASSETS_DIR, f"temp_bg_{int(time.time())}.mp4")
    temp_s1 = os.path.join(ASSETS_DIR, f"temp_s1_{int(time.time())}.mp4")
    
    target_url = str(url).strip()
    if not target_url.startswith("http") and not target_url.startswith("file://"):
        m_job = re.search(r"(\d{15,})", target_url)
        if m_job:
            target_url = f"https://www.upwork.com/jobs/~02{m_job.group(1)}"
        else:
            target_url = f"https://www.upwork.com/jobs/~{target_url}"

    print(f"Opening live job URL via sb_cdp.Chrome: {target_url}...")
    sb = sb_cdp.Chrome()
    temp_local_html = None
    try:
        sb.set_window_rect(0, 0, 1728, 1080)
        sb.goto(target_url)
        time.sleep(5)

        page_src = (sb.get_page_source() or "").lower()
        page_title = (sb.get_page_title() or "").lower()
        body_text = (sb.get_text("body") or "").strip()
        body_lower = body_text.lower()

        is_private = "this job is a private listing" in page_src or "job is no longer available" in page_src
        challenge_markers = (
            "just a moment",
            "verify you are human",
            "checking your browser",
            "attention required",
            "cf-turnstile",
            "challenges.cloudflare.com",
            "enable javascript and cookies to continue",
        )
        cf_marker = next((m for m in challenge_markers if m in page_title or m in body_lower or m in page_src), None)

        if is_private or cf_marker:
            reason = "PRIVATE_OR_CLOSED_JOB" if is_private else f"CLOUDFLARE_OR_CHALLENGE_BLOCKED: '{cf_marker}'"
            m_id = re.search(r"(\d{15,})", target_url)
            raw_id = m_id.group(1) if m_id else ""
            if raw_id.startswith("02") and len(raw_id) >= 20:
                raw_id = raw_id[2:]
            job_data = get_job_data_from_db(raw_id) if raw_id else None
            temp_local_html = create_local_job_html(job_data) if job_data else None
            if temp_local_html:
                import pathlib
                local_uri = pathlib.Path(os.path.abspath(temp_local_html)).as_uri()
                print(f"[Render-Fallback] {reason} -> rendering clean local Upwork job template: {local_uri}")
                sb.goto(local_uri)
                time.sleep(1.5)
                body_text = (sb.get_text("body") or "").strip()
            else:
                raise RuntimeError(reason)

        if strict_under_5:
            m_prop = re.search(r"Proposals[\s:\r\n]+(10 to 15|15 to 20|20 to 50|50\+)", body_text, re.I)
            if m_prop:
                raise RuntimeError(f"PROPOSALS_OVER_10:{m_prop.group(1)}")

        # Clean cookie/dark filters, sticky banner popups, and logged-out Log in / Sign up buttons
        try:
            sb.execute_script("""
                const ids = ['onetrust-consent-sdk', 'onetrust-pc-dark-filter', 'onetrust-banner-sdk'];
                ids.forEach(id => {
                    const el = document.getElementById(id);
                    if (el) el.remove();
                });
                document.querySelectorAll('.onetrust-pc-dark-filter').forEach(d => d.remove());
                document.querySelectorAll('.login-link, .pathfinder-signup-cta-pill, a[href="/ab/account-security/login"], a[href="/nx/signup/"]').forEach(el => {
                    el.remove();
                });
                document.querySelectorAll('a, button').forEach(el => {
                    const txt = (el.textContent || '').trim();
                    const rect = el.getBoundingClientRect();
                    if (rect.top < 110 && /^(log\\s*in|sign\\s*up)$/i.test(txt)) {
                        el.remove();
                    }
                });
                // Remove the right-column "Explore Upwork opportunities for free" Sign up / Log in card
                document.querySelectorAll('h1, h2, h3, h4, p, div, span').forEach(el => {
                    if (el.children.length <= 2 && /explore upwork opportunities for free/i.test((el.textContent || '').trim())) {
                        let box = el.closest('.air3-card, section, [data-test*="signup"]');
                        if (!box) {
                            box = el.parentElement;
                            while (box && box.parentElement && box.parentElement.getBoundingClientRect().width < 550) {
                                box = box.parentElement;
                            }
                        }
                        if (box && box.getBoundingClientRect().width < 550) {
                            box.remove();
                        }
                    }
                });
            """)
        except Exception:
            pass

        def get_frame():
            data = sb.loop.run_until_complete(
                sb.page.send(mycdp.page.capture_screenshot(format_="png"))
            )
            return base64.b64decode(data)

        cmd = [
            FFMPEG_EXE, "-y",
            "-f", "image2pipe", "-vcodec", "png", "-r", str(FPS),
            "-i", "pipe:0",
            "-vf", f"scale={width}:{height}",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18",
            "-pix_fmt", "yuv420p",
            temp_bg
        ]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        # Phase 1: 0 to 2.4s (Hold at top y=0 while saying "Hey how's it going?")
        p1_frames = int(2.4 * FPS)
        sb.execute_script("window.scrollTo(0, 0);")
        top_frame = get_frame()
        for _ in range(p1_frames):
            proc.stdin.write(top_frame)

        # Phase 2: 0.3s lightning-fast flick down (0 -> MAX_SCROLL_Y)
        p2_frames = max(1, int(0.3 * FPS)) # 7-8 frames
        for i in range(p2_frames):
            prog = (i + 1) / float(p2_frames)
            ease = 3 * (prog ** 2) - 2 * (prog ** 3)
            y = int(ease * MAX_SCROLL_Y)
            sb.execute_script(f"window.scrollTo(0, {y});")
            f = get_frame()
            proc.stdin.write(f)

        # Phase 3: 0.35s quick glance at job description
        p3_frames = max(1, int(0.35 * FPS)) # ~9 frames
        bottom_frame = get_frame()
        for _ in range(p3_frames):
            proc.stdin.write(bottom_frame)

        # Phase 4: 0.2s lightning-fast flick back up to top (MAX_SCROLL_Y -> 0)
        p4_frames = max(1, int(0.2 * FPS)) # 5 frames
        for i in range(p4_frames):
            prog = (i + 1) / float(p4_frames)
            ease = 3 * (prog ** 2) - 2 * (prog ** 3)
            y = int((1.0 - ease) * MAX_SCROLL_Y)
            sb.execute_script(f"window.scrollTo(0, {y});")
            f = get_frame()
            proc.stdin.write(f)

        # Phase 5: Hold at top y=0 for the rest of Scene 1
        sb.execute_script("window.scrollTo(0, 0);")
        final_top = get_frame()
        written = p1_frames + p2_frames + p3_frames + p4_frames
        p5_frames = total_frames - written
        for _ in range(p5_frames):
            proc.stdin.write(final_top)

        proc.stdin.close()
        proc.wait()
    finally:
        try:
            sb.quit()
        except Exception:
            pass
        if temp_local_html and os.path.exists(temp_local_html):
            try:
                os.remove(temp_local_html)
            except Exception:
                pass
        
    print("Background recording complete. Compositing Scene 1...")
    # Render Scene 1: background + self-contained webcam + alpha mask
    filter_s1 = (
        "[0:v]scale=1728:1080,setsar=1[bg];"
        "[1:v][2:v]alphamerge[cam];"
        "[bg][cam]overlay=0:0[v]"
    )
    cmd_s1 = [
        FFMPEG_EXE, "-y",
        "-i", temp_bg,
        "-i", SCENE1_WEBCAM,
        "-loop", "1", "-t", str(TRANSITION_SEC), "-i", MASK_PATH,
        "-filter_complex", filter_s1,
        "-map", "[v]",
        "-map", "1:a",
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18", "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        temp_s1
    ]
    subprocess.run(cmd_s1, check=True)
    
    ass_path = os.path.abspath(os.path.join(ASSETS_DIR, "subtitles_master.ass")).replace("\\", "/")
    if os.path.exists(ass_path):
        print("Con-catenating Scene 1 & Scene 2 with 1.15x speed & compact ASS subtitles...")
        escaped_ass = ass_path.replace(":", r"\:")
        video_filter = f"setpts=PTS/{SPEED},fps=30,ass='{escaped_ass}'"
    else:
        print("Con-catenating Scene 1 & Scene 2 with 1.15x speed (no subtitles)...")
        video_filter = f"setpts=PTS/{SPEED},fps=30"
    
    filter_concat = (
        f"[0:v][0:a][1:v][1:a]concat=n=2:v=1:a=1[cv][ca];"
        f"[cv]{video_filter}[v];"
        f"[ca]atempo={SPEED}[a]"
    )
    cmd_concat = [
        FFMPEG_EXE, "-y",
        "-i", temp_s1,
        "-i", SCENE2_MASTER,
        "-filter_complex", filter_concat,
        "-map", "[v]",
        "-map", "[a]",
        "-r", "30",
        "-video_track_timescale", "30000",
        "-c:v", "libx264", "-profile:v", "main", "-level:v", "4.0",
        "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-ar", "48000", "-ac", "2", "-b:a", "128k",
        "-movflags", "+faststart",
        out_video_path
    ]
    subprocess.run(cmd_concat, check=True)
    
    # Cleanup temps
    for p in [temp_bg, temp_s1]:
        if os.path.exists(p):
            try: os.remove(p)
            except Exception: pass

    base_id = os.path.splitext(os.path.basename(out_video_path))[0]
    thumb_path = os.path.join(PUBLIC_THUMBS_DIR, f"{base_id}.jpg")
    try:
        save_loom_thumbnail(out_video_path, thumb_path)
    except Exception as thumb_err:
        print(f"Warning: Could not generate thumbnail: {thumb_err}")

    dur_sec = time.time() - t0
    file_size_mb = os.path.getsize(out_video_path) / (1024 * 1024)
    print(f"Video generated in {dur_sec:.1f}s | Size: {file_size_mb:.2f} MB | Saved to: {out_video_path}")
    return {
        "success": True,
        "duration_sec": dur_sec,
        "size_mb": file_size_mb,
        "output_path": out_video_path,
        "thumbnail_path": thumb_path
    }

if __name__ == "__main__":
    strict_flag = "--strict-under-5" in sys.argv
    pos_args = [a for a in sys.argv[1:] if not a.startswith("--")]
    test_url = pos_args[0] if len(pos_args) > 0 else "https://www.upwork.com/jobs/~022121736800735949407"
    out_file = pos_args[1] if len(pos_args) > 1 else os.path.join(PUBLIC_VIDEOS_DIR, "test_render_engine.mp4")
    res = generate_proposal_video(test_url, out_file, strict_under_5=strict_flag)
    print("Result:", res)
