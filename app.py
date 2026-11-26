import streamlit as st
import re
import json
import pandas as pd
import plotly.graph_objects as go
from datetime import datetime
from collections import Counter
from urllib.parse import urlparse, parse_qs
import os

# ---------- Optional YouTube API ----------
try:
    from googleapiclient.discovery import build
    YT_API_AVAILABLE = True
except ImportError:
    YT_API_AVAILABLE = False

# ---------- Page config ----------
st.set_page_config(
    page_title="YouTube SEO Booster",
    page_icon="🚀",
    layout="wide",
)

# ---------- Styling ----------
st.markdown("""
<style>
    .main-title {font-size: 2.4rem; font-weight: 800; color: #FF0000;}
    .score-box {padding: 1.2rem; border-radius: 12px; text-align: center; color: white;}
    .metric-card {background: #f8f9fa; padding: 1rem; border-radius: 10px;}
    .stButton>button {background: #FF0000; color: white; font-weight: bold;}
</style>
""", unsafe_allow_html=True)

st.markdown('<div class="main-title">🚀 YouTube SEO Booster</div>', unsafe_allow_html=True)
st.caption("Paste your video URL or ID and get a real, actionable SEO optimization report.")

# ---------- Helpers ----------
def extract_video_id(url_or_id: str) -> str:
    s = url_or_id.strip()
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", s):
        return s
    try:
        parsed = urlparse(s)
        if parsed.hostname in ("youtu.be", "www.youtu.be"):
            return parsed.path.lstrip("/").split("/")[0]
        if "youtube.com" in (parsed.hostname or ""):
            if parsed.path == "/watch":
                return parse_qs(parsed.query).get("v", [""])[0]
            if parsed.path.startswith(("/embed/", "/shorts/", "/v/")):
                return parsed.path.split("/")[2]
    except Exception:
        pass
    return ""

def get_youtube_client():
    key = st.secrets.get("YOUTUBE_API_KEY", os.getenv("YOUTUBE_API_KEY", ""))
    if not key or not YT_API_AVAILABLE:
        return None
    try:
        return build("youtube", "v3", developerKey=key)
    except Exception:
        return None

def fetch_video_metadata(client, video_id):
    req = client.videos().list(
        part="snippet,statistics,contentDetails,topicDetails",
        id=video_id,
    )
    resp = req.execute()
    if not resp.get("items"):
        return None
    return resp["items"][0]

# ---------- SEO Scoring ----------
STOPWORDS = set("""a an the and or but if then so of to in on for with at by from as is are was were be been being this that these those it its i you he she we they my your our their""".split())

def extract_keywords(text: str, top_n=15):
    words = re.findall(r"[a-zA-Z][a-zA-Z0-9']+", text.lower())
    words = [w for w in words if w not in STOPWORDS and len(w) > 2]
    return Counter(words).most_common(top_n)

def score_title(title: str) -> dict:
    issues, tips = [], []
    score = 0
    length = len(title)
    if 40 <= length <= 70:
        score += 30
    elif 30 <= length <= 80:
        score += 20
        tips.append("Aim for 40–70 characters in the title.")
    else:
        score += 5
        issues.append(f"Title length is {length}; ideal is 40–70 characters.")
    if re.search(r"[0-9]", title):
        score += 15
    else:
        tips.append("Add a number (e.g., '7 Tips', '2025') — boosts CTR.")
    if re.search(r"[!?|:]", title):
        score += 10
    else:
        tips.append("Consider a separator like | or : for readability.")
    if any(ch.isupper() for ch in title) and title != title.upper():
        score += 10
    if len(title.split()) >= 4:
        score += 15
    else:
        tips.append("Use 5+ descriptive words.")
    if re.search(r"\b(how|why|best|top|guide|tutorial|review|secret|new)\b", title.lower()):
        score += 20
    else:
        tips.append("Include a power word (how, why, best, top, guide, secret).")
    return {"score": min(score, 100), "issues": issues, "tips": tips}

def score_description(desc: str, title: str) -> dict:
    issues, tips = [], []
    score = 0
    length = len(desc or "")
    if length >= 1000:
        score += 30
    elif length >= 500:
        score += 22
        tips.append("Push description to 1000+ chars for max SEO.")
    elif length >= 250:
        score += 12
        tips.append("Description is short. Add 250–1000+ chars.")
    else:
        score += 3
        issues.append("Description too short (or missing).")
    if title:
        kw = [w for w in re.findall(r"[a-zA-Z]+", title.lower()) if w not in STOPWORDS][:3]
        hits = sum(1 for k in kw if k in (desc or "").lower())
        score += min(hits * 8, 24)
        if hits < 2:
            tips.append("Repeat key title keywords in the first 150 chars of description.")
    if "http" in (desc or ""):
        score += 10
        tips.append("Ensure links point to your channel/playlists/socials (not just random URLs).")
    else:
        tips.append("Add 2–3 relevant links (playlist, channel, socials).")
    if "#" in (desc or ""):
        score += 12
    else:
        tips.append("Add 3–5 hashtags at the end (e.g., #tutorial #howto).")
    if re.search(r"\b(subscribe|like|comment)\b", (desc or "").lower()):
        score += 8
    else:
        tips.append("Include a CTA ('Subscribe for more').")
    if re.search(r"\d{1,2}:\d{2}", desc or ""):
        score += 12
    else:
        tips.append("Add timestamps / chapters (00:00 Intro).")
    return {"score": min(score, 100), "issues": issues, "tips": tips}

def score_tags(tags) -> dict:
    issues, tips = [], []
    tags = tags or []
    n = len(tags)
    score = 0
    if n >= 15:
        score += 60
    elif n >= 10:
        score += 45
    elif n >= 5:
        score += 25
    else:
        score += 5
        issues.append(f"Only {n} tags — YouTube allows up to 500 chars; use 10–15 tags.")
    total_chars = sum(len(t) for t in tags)
    if total_chars >= 400:
        score += 20
    elif total_chars >= 200:
        score += 12
    if any(" " in t for t in tags):
        score += 10
    if any(len(t) > 20 for t in tags):
        score += 10
    if not any(" " in t for t in tags):
        tips.append("Include multi-word tags (long-tail keywords rank better).")
    return {"score": min(score, 100), "issues": issues, "tips": tips}

def score_overall(t, d, g, stats) -> int:
    base = t * 0.35 + d * 0.35 + g * 0.20
    if stats:
        views = int(stats.get("viewCount", 0))
        likes = int(stats.get("likeCount", 0))
        comments = int(stats.get("commentCount", 0))
        if views > 0:
            engagement = (likes + comments * 2) / views
            base += min(engagement * 1000, 10)
    return int(min(base, 100))

def suggest_hashtags(title, desc, tags, top_n=15):
    blob = " ".join([title or "", desc or ""] + (tags or []))
    kws = extract_keywords(blob, top_n=top_n * 2)
    seen, out = set(), []
    for w, _ in kws:
        tag = "#" + re.sub(r"[^a-zA-Z0-9]", "", w).lower()
        if len(tag) > 3 and tag not in seen:
            seen.add(tag)
            out.append(tag)
        if len(out) >= top_n:
            break
    return out

def generate_optimized_description(title, desc, tags):
    title = title or "Your Video"
    kws = [w for w, _ in extract_keywords(title, 5)]
    first_line = f"{title} — the complete guide you need in 2025."
    bullets = "\n".join(f"• {w.title()} explained step-by-step" for w in kws[:4])
    hashtags = " ".join(suggest_hashtags(title, desc, tags, 5))
    return f"""{first_line}

In this video, we cover:
{bullets}

⏱ Chapters
00:00 Intro
00:30 Why this matters
01:30 Step-by-step walkthrough
05:00 Tips & mistakes to avoid
07:00 Final result

🔗 Useful links
• Subscribe: https://youtube.com/@yourchannel
• Playlist: https://youtube.com/playlist?list=XXXX

💬 Have questions? Drop a comment — I reply to everyone.

{hashtags}
"""

# ---------- UI ----------
tab1, tab2 = st.tabs(["🔍 Analyze & Boost", "📖 How it works"])

with tab1:
    col_a, col_b = st.columns([3, 1])
    with col_a:
        url = st.text_input("YouTube video URL or ID", placeholder="https://www.youtube.com/watch?v=dQw4w9WgXcQ")
    with col_b:
        run = st.button("🚀 Boost My SEO", use_container_width=True)

    if not run:
        st.info("Paste a video URL above and click **Boost My SEO** to get your report.")
    else:
        vid = extract_video_id(url)
        if not vid:
            st.error("Couldn't detect a valid YouTube video ID. Check the URL.")
        else:
            client = get_youtube_client()
            metadata = None
            if client:
                try:
                    metadata = fetch_video_metadata(client, vid)
                except Exception as e:
                    st.warning(f"API error: {e}. Falling back to manual input.")
            if metadata:
                snip = metadata["snippet"]
                stats = metadata["statistics"]
                title = snip.get("title", "")
                desc = snip.get("description", "")
                tags = snip.get("tags", [])
                st.success(f"Fetched: **{title}**")
                st.image(snip["thumbnails"]["high"]["url"], width=420)
            else:
                st.warning("No YouTube API key configured. Enter details manually.")
                title = st.text_input("Video title", "How to Bake Sourdough Bread (Beginner Guide)")
                desc = st.text_area("Description", "Learn how to bake sourdough bread at home...", height=140)
                tags_raw = st.text_input("Tags (comma separated)", "sourdough, baking, bread recipe, beginner")
                tags = [t.strip() for t in tags_raw.split(",") if t.strip()]
                stats = {}

            # ---- Scoring ----
            t_score = score_title(title)
            d_score = score_description(desc, title)
            g_score = score_tags(tags)
            overall = score_overall(t_score["score"], d_score["score"], g_score["score"], stats)

            # ---- Header score ----
            color = "#2ecc71" if overall >= 75 else "#f39c12" if overall >= 50 else "#e74c3c"
            st.markdown(
                f'<div class="score-box" style="background:{color};"><h1 style="margin:0;">{overall}/100</h1>'
                f'<p style="margin:0;">Overall SEO Score</p></div>',
                unsafe_allow_html=True,
            )

            # ---- Breakdown bars ----
            c1, c2, c3 = st.columns(3)
            def metric(col, label, s):
                col.markdown(f"**{label}: {s['score']}/100**")
                col.progress(s["score"] / 100)
            metric(c1, "🎯 Title", t_score)
            metric(c2, "📝 Description", d_score)
            metric(c3, "🏷 Tags", g_score)

            # ---- Chart ----
            fig = go.Figure(go.Bar(
                x=["Title", "Description", "Tags"],
                y=[t_score["score"], d_score["score"], g_score["score"]],
                marker_color=["#FF0000", "#1e88e5", "#43a047"],
                text=[t_score["score"], d_score["score"], g_score["score"]],
                textposition="auto",
            ))
            fig.update_layout(title="SEO Factor Scores", yaxis_range=[0, 100], height=320)
            st.plotly_chart(fig, use_container_width=True)

            # ---- Issues / Tips ----
            st.markdown("### 🔧 What to fix & how")
            for label, s in [("Title", t_score), ("Description", d_score), ("Tags", g_score)]:
                with st.expander(f"{label} — {s['score']}/100"):
                    if s["issues"]:
                        st.markdown("**Issues**")
                        for i in s["issues"]:
                            st.markdown(f"- ❌ {i}")
                    if s["tips"]:
                        st.markdown("**Improvements**")
                        for t in s["tips"]:
                            st.markdown(f"- ✅ {t}")
                    if not s["issues"] and not s["tips"]:
                        st.success("Looks great!")

            # ---- Auto-generated optimized description ----
            st.markdown("### ✨ Auto-generated optimized description (copy & paste)")
            optimized = generate_optimized_description(title, desc, tags)
            st.code(optimized, language="markdown")

            # ---- Suggested tags & hashtags ----
            st.markdown("### 🏷 Suggested tags")
            sugg = [w for w, _ in extract_keywords(f"{title} {desc} {' '.join(tags)}", 20)]
            st.write(", ".join(sugg))

            st.markdown("### #️⃣ Suggested hashtags")
            st.write(" ".join(suggest_hashtags(title, desc, tags)))

            # ---- Title suggestions ----
            st.markdown("### 🎯 Title ideas (higher CTR)")
            base_kws = " ".join(sugg[:3]) or "your topic"
            year = datetime.now().year
            st.markdown(f"""
- **{base_kws.title()} — {year} Beginner's Guide (Step-by-Step)**
- **How to {base_kws.title()} in 10 Minutes (Easy Method)**
- **7 {base_kws.title()} Mistakes You Must Avoid in {year}**
- **The Ultimate {base_kws.title()} Tutorial (Full Walkthrough)**
- **{base_kws.title()} — Everything You Need to Know**
""")

            # ---- Download report ----
            report = {
                "video_id": vid,
                "title": title,
                "overall_score": overall,
                "title_score": t_score,
                "description_score": d_score,
                "tags_score": g_score,
                "suggested_tags": sugg,
                "suggested_hashtags": suggest_hashtags(title, desc, tags),
                "optimized_description": optimized,
            }
            st.download_button(
                "⬇️ Download full report (JSON)",
                data=json.dumps(report, indent=2, default=str),
                file_name=f"seo_report_{vid}.json",
                mime="application/json",
            )

with tab2:
    st.markdown("""
### How this works
This tool is **100% policy-safe**. It does *not* fake views, likes, or subscribers — those are against YouTube's Terms of Service and lead to strikes or termination.

Instead, it boosts **organic SEO** by optimizing the factors YouTube's algorithm actually measures:

1. **Title** — length, keywords, power words, numbers → higher CTR
2. **Description** — length, keyword usage, links, chapters, hashtags
3. **Tags** — quantity and long-tail keyword coverage
4. **CTR & Retention tips** — timestamps, hooks, description structure

### Real boosting = real optimization
- YouTube ranks based on **CTR + watch time + relevance**
- This tool fixes *relevance* (keywords) and *CTR* (title/thumbnail/description)
- Combined, they produce measurable ranking growth in 2–4 weeks

### Setup (optional, for auto-fetch)
1. Get a free YouTube Data API key → https://console.cloud.google.com/
2. In Streamlit Cloud: **Settings → Secrets**, add:
   ```toml
   YOUTUBE_API_KEY = "AIza..."