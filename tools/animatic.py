import subprocess, os
F='tools/Montserrat-ExtraBold.ttf'
D='02_images/ryadom/'
# (file, seconds, subtitle, crop_focus) crop_focus: None or (x_frac,y_frac,zoom)
S=[
('01b_empty_chair_closeup.jpg',1.5,'',None),
('01d_voice_message.jpg',2.0,'Папа (голосовое): «Маш, прости. Смена»',None),
('01a_hall_wide.jpg',2.0,'',None),
('01c_masha_backstage.jpg',1.5,'',None),
('02a_masha_empty_chair.jpg',4.5,'Президентская платформа «Россия — страна возможностей»|Конкурс «Это у нас семейное»|Задание: снять историю своей семьи',None),
('02b_masha_films_family.jpg',3.5,'Маша: «Сниму для конкурса папину смену»',None),
('03a_snowplow_road.jpg',3.0,'Ролик для конкурса «Это у нас семейное»: папа расчищает дорогу к школе',None),
('03b_school_bus.jpg',2.5,'',None),
('03c_thermos.jpg',2.5,'',None),
('04a_masha_program.jpg',3.0,'Маша: «Пап, завтра концерт. Придёшь?»',None),
('04c_program_handover.jpg',4.0,[('Павел: «Ты перестала звать…»',0,1.7),('Маша: «Я перестала ждать ответа»',1.8,3.6)],None),
('04b_pavel_realizes.jpg',3.0,'Конкурсный ролик дочери: папа впервые видит себя её глазами',None),
('05a_pavel_shift_card.jpg',2.5,'Павел снимает свою смену с графика',None),
('05b_keys_handoff.jpg',4.0,'Павел: «Подменишь меня утром? У Маши концерт»',None),
('06a_pavel_enters.jpg',2.5,'На следующий день',None),
('06c_father_in_chair_closeup.jpg',2.5,'',None),
('06d_masha_plays_smile.jpg',3.5,'',None),
('06b_father_in_seat.jpg',2.5,'',None),
('07a_masha_video.jpg',3.5,'Ролик Маши для конкурса «Это у нас семейное»:|«Мой папа — рядом»',None),
('07c_family_final.jpg',4.5,'РЯДОМ\nУ каждой возможности есть своя история|Президентская платформа «Россия — страна возможностей»',None),
]
os.makedirs('/tmp/anim',exist_ok=True); parts=[]
def esc(t): return t.replace('\\','\\\\').replace(':','\\:').replace("'","\u2019").replace(',','\\,')
for i,(f,d,sub,c) in enumerate(S):
    n=int(d*30); o=f'/tmp/anim/{i:02d}.mp4'
    if c: x,y,z=c; pre=f"crop=iw/{z}:ih/{z}:iw*{x}-iw/{z}/2:ih*{y}-ih/{z}/2,"
    else: pre=''
    vf=pre+f"scale=1080:1920,zoompan=z='1+0.0008*on':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={n}:s=1080x1920:fps=30"
    if sub:
        import textwrap
        title=sub.split('\n')
        lines=[title[0]] if len(title)>1 else []
        for part in (title[1:] if len(title)>1 else title):
            for seg in part.split('|'): lines+=textwrap.wrap(seg,26)
        sizes=[72 if (k==0 and len(title)>1) else 46 for k in range(len(lines))]
        steps=[fs+34 for fs in sizes]
        y0=1790-sum(steps); ys=[y0+sum(steps[:k]) for k in range(len(lines))]
        for k,l in enumerate(lines):
            fs=72 if (k==0 and len(title)>1) else 46
            vf+=f",drawtext=fontfile={F}:text='{esc(l)}':fontsize={fs}:fontcolor=white:borderw=2:bordercolor=black@0.7:x=(w-text_w)/2:y={ys[k]}:box=1:boxcolor=black@0.35:boxborderw=12"
    subprocess.run(['ffmpeg','-y','-loglevel','error','-loop','1','-i',D+f,'-vf',vf,'-frames:v',str(n),'-c:v','libx264','-preset','veryfast','-pix_fmt','yuv420p',o],check=True)
    parts.append(o)
open('/tmp/anim/l.txt','w').write(''.join(f"file '{p}'\n" for p in parts))
subprocess.run(['ffmpeg','-y','-loglevel','error','-f','concat','-safe','0','-i','/tmp/anim/l.txt','-f','lavfi','-t',str(sum(s[1] for s in S)),'-i','anullsrc=r=48000:cl=stereo','-c:v','copy','-c:a','aac','-b:a','192k','-shortest','03_animatic/ryadom_animatic_draft.mp4'],check=True)
t=0
for f,d,sub,c in S: print(f"{t:5.1f}–{t+d:5.1f}  {f}  {sub}"); t+=d
