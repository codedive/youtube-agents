import os
import requests
import random
from groq import Groq
from gtts import gTTS
from moviepy.editor import *
from moviepy.video.fx.all import fadein, fadeout

# 🔑 Import API keys from config file
try:
    from config import GROQ_API_KEY, PEXELS_API_KEY
except ImportError:
    print("❌ Error: config.py not found!")
    print("📝 Please copy config.example.py to config.py and add your API keys")
    exit(1)

# Initialize API clients
client = Groq(api_key=GROQ_API_KEY)

# 📁 folders
os.makedirs("output", exist_ok=True)
os.makedirs("output/clips", exist_ok=True)

# 🧠 STEP 1: Topic generate
def generate_topic():
    prompt = "Give me 1 short unique topic for kitchen gardening in India in 5-7 words only"
    
    res = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": prompt}]
    )
    
    return res.choices[0].message.content.strip()

# ✍️ STEP 2: Script
def generate_script(topic):
    prompt = f"""
Write a 30-second Hindi YouTube video script on: {topic}

Requirements:
- Write ONLY in Hindi (Devanagari script)
- 5-7 short sentences
- Start with a hook
- Include 2-3 quick tips
- End with call to action
- No English words
- Keep it conversational and engaging

Format: Just the script, nothing else.
"""
    
    res = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": prompt}]
    )
    
    return res.choices[0].message.content.strip()

# 🎥 STEP 3: Download video clips from Pexels
def download_videos(query, num_videos=3):
    headers = {"Authorization": PEXELS_API_KEY}
    url = f"https://api.pexels.com/videos/search?query={query}&per_page={num_videos}&orientation=landscape"
    
    try:
        response = requests.get(url, headers=headers)
        data = response.json()
        
        video_files = []
        for idx, video in enumerate(data.get('videos', [])[:num_videos]):
            video_url = video['video_files'][0]['link']
            
            video_path = f"output/clips/clip_{idx}.mp4"
            print(f"Downloading clip {idx+1}...")
            
            vid_data = requests.get(video_url)
            with open(video_path, 'wb') as f:
                f.write(vid_data.content)
            
            video_files.append(video_path)
        
        return video_files
    except:
        print("⚠️ Pexels download failed, using colored backgrounds")
        return None

# 🔊 STEP 4: Audio with better voice
def create_audio(text):
    tts = gTTS(text=text, lang='hi', slow=False)
    file = "output/audio.mp3"
    tts.save(file)
    return file

# 📝 STEP 5: Create Hindi subtitles (simplified)
def create_subtitles_simple(text, duration, video_width=1280):
    """Create simple text overlays without ImageMagick"""
    try:
        from moviepy.video.tools.subtitles import SubtitlesClip
        
        # Split text into sentences
        sentences = text.replace('।', '.').split('.')
        sentences = [s.strip() for s in sentences if s.strip()]
        
        # Create subtitle entries
        subs = []
        time_per_sentence = duration / max(len(sentences), 1)
        
        for i, sentence in enumerate(sentences):
            start = i * time_per_sentence
            end = (i + 1) * time_per_sentence
            subs.append(((start, end), sentence))
        
        # Simple text generator
        def generator(txt):
            return TextClip(
                txt,
                fontsize=45,
                color='white',
                bg_color='black',
                size=(video_width - 100, None),
                method='caption'
            )
        
        subtitles = SubtitlesClip(subs, generator)
        return subtitles.set_position(('center', 'bottom'))
    except:
        return None

# 🎥 STEP 6: Create professional video with real footage (PIL-free)
def create_professional_video(audio_file, script, video_clips=None):
    audio = AudioFileClip(audio_file)
    duration = audio.duration
    
    # Try to use downloaded clips
    if video_clips and len(video_clips) > 0:
        print("   Processing downloaded video clips...")
        clips = []
        clip_duration = duration / len(video_clips)
        
        for idx, vid_path in enumerate(video_clips):
            try:
                # Load video
                clip = VideoFileClip(vid_path)
                
                # Take first few seconds
                end_time = min(clip_duration, clip.duration)
                clip = clip.subclip(0, end_time)
                
                # Use ffmpeg for resizing (bypasses PIL)
                clip = clip.resize(height=720)  # Resize by height, maintain aspect
                
                # Crop to 16:9 ratio (1280x720)
                w, h = clip.size
                if w > 1280:
                    # Crop width
                    x_center = w // 2
                    clip = clip.crop(x1=x_center-640, x2=x_center+640, y1=0, y2=720)
                
                # Ensure exact size
                if clip.size != (1280, 720):
                    clip = clip.crop(width=1280, height=720, x_center=clip.w//2, y_center=clip.h//2)
                
                # Set correct duration
                clip = clip.set_duration(clip_duration)
                
                # Add fade effects
                clip = clip.fx(fadein, 0.5).fx(fadeout, 0.5)
                
                clips.append(clip)
                print(f"   ✓ Processed clip {idx+1}")
                
            except Exception as e:
                print(f"   ⚠️ Error with clip {idx+1}: {str(e)[:80]}")
                # Fallback to colored background with zoom
                color = [(34,139,34), (46,139,87), (60,179,113)][idx % 3]
                clip = ColorClip(size=(1280,720), color=color, duration=clip_duration)
                clip = clip.resize(lambda t: 1 + 0.08*t/clip_duration)  # Slow zoom
                clip = clip.fx(fadein, 0.3).fx(fadeout, 0.3)
                clips.append(clip)
        
        if clips:
            final_clip = concatenate_videoclips(clips)
        else:
            final_clip = create_colored_background(duration)
    else:
        print("   Using enhanced colorful backgrounds...")
        final_clip = create_colored_background(duration)
    
    # Add audio
    final_clip = final_clip.set_audio(audio)
    
    # Try to add simple subtitles
    print("   Adding subtitles...")
    try:
        subtitles = create_subtitles_simple(script, duration)
        if subtitles:
            final_clip = CompositeVideoClip([final_clip, subtitles])
            print("   ✓ Subtitles added")
    except Exception as e:
        print(f"   ⚠️ Subtitles skipped")
    
    output = "output/final_video.mp4"
    print("   Rendering final video...")
    final_clip.write_videofile(output, fps=24, codec='libx264', audio_codec='aac', threads=4, preset='medium')
    
    return output

def create_colored_background(duration):
    """Create attractive colored backgrounds with zoom effects"""
    colors = [
        (34,139,34),   # Forest Green
        (46,139,87),   # Sea Green
        (60,179,113),  # Medium Sea Green
        (102,205,170)  # Medium Aquamarine
    ]
    
    clips = []
    num_clips = 4
    clip_duration = duration / num_clips
    
    for i, color in enumerate(colors):
        clip = ColorClip(size=(1280,720), color=color, duration=clip_duration)
        
        # Add zoom effect
        clip = clip.resize(lambda t: 1 + 0.05*t/clip_duration)
        
        # Add fade
        clip = clip.fx(fadein, 0.5).fx(fadeout, 0.5)
        clips.append(clip)
    
    return concatenate_videoclips(clips)

# 🚀 MAIN
def run():
    print("🎬 Starting YouTube Video Creation...\n")
    
    print("📝 Step 1: Generating topic...")
    topic = generate_topic()
    print(f"✅ Topic: {topic}\n")

    print("✍️ Step 2: Writing Hindi script...")
    script = generate_script(topic)
    print(f"✅ Script ready!\n")
    print(f"📄 Script preview: {script[:150]}...\n")

    print("🎥 Step 3: Downloading real gardening videos...")
    video_clips = download_videos("plants gardening green", 3)
    if video_clips:
        print(f"✅ Downloaded {len(video_clips)} real video clips\n")
    else:
        print("⚠️ Download failed, will use enhanced backgrounds\n")

    print("🔊 Step 4: Creating voiceover...")
    audio = create_audio(script)
    print("✅ Audio created\n")

    print("🎬 Step 5: Creating professional video...")
    print("   - Processing real video footage")
    print("   - Adding fade transitions")
    print("   - Adding Hindi subtitles")
    video = create_professional_video(audio, script, video_clips)

    print("\n" + "="*60)
    print("✅ VIDEO READY!")
    print("="*60)
    print(f"📹 Location: {video}")
    print(f"📝 Topic: {topic}")
    print("="*60)

if __name__ == "__main__":
    run()