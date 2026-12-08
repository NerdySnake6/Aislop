# Сборка анимации из клипов 04_video/clips с титрами (по таймингу tools/animatic.py)
import subprocess,textwrap,os
src=open('tools/animatic.py').read()
S=eval(src[src.index('S=[')+2:src.index(']\nos.makedirs')+1])
F='tools/Montserrat-ExtraBold.ttf'
def esc(t): return t.replace('\\','\\\\').replace(':','\\:').replace("'","\u2019").replace(',','\\,')
os.makedirs('/tmp/bv',exist_ok=True);parts=[]
for i,(f,d,sub,c) in enumerate(S):
    clip='04_video/clips/'+f.replace('.jpg','.mp4')
    pre=''
    if c: x,y,z=c; pre=f"crop=iw/{z}:ih/{z}:iw*{x}-iw/{z}/2:ih*{y}-ih/{z}/2,"
    vf=pre+"scale=1080:1920:flags=lanczos,fps=30,setsar=1"
    if sub:
        title=sub.split('\n'); lines=[title[0]] if len(title)>1 else []
        for part in (title[1:] if len(title)>1 else title):
            for seg in part.split('|'): lines+=textwrap.wrap(seg,26)
        y0=1760-len(lines)*66
        for k,l in enumerate(lines):
            fs=72 if (k==0 and len(title)>1) else 46
            vf+=f",drawtext=fontfile={F}:text='{esc(l)}':fontsize={fs}:fontcolor=white:borderw=2:bordercolor=black@0.7:x=(w-text_w)/2:y={y0+k*66}:box=1:boxcolor=black@0.35:boxborderw=12"
    o=f'/tmp/bv/{i:02d}.mp4'
    subprocess.run(['ffmpeg','-y','-loglevel','error','-i',clip,'-t',str(d),'-vf',vf+f",tpad=stop_mode=clone:stop_duration=2",'-t',str(d),'-an','-c:v','libx264','-preset','veryfast','-crf','18','-pix_fmt','yuv420p',o],check=True)
    parts.append(o)
open('/tmp/bv/l.txt','w').write(''.join(f"file '{p}'\n" for p in parts))
T=sum(s[1] for s in S)
subprocess.run(['ffmpeg','-y','-loglevel','error','-f','concat','-safe','0','-i','/tmp/bv/l.txt','-f','lavfi','-t',str(T),'-i','anullsrc=r=48000:cl=stereo','-c:v','copy','-c:a','aac','-b:a','192k','-shortest','04_video/ryadom_animation.mp4'],check=True)
print('ok',T)
