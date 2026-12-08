# Финальный ролик: анимация + голос + музыка (AAC 320k)
import subprocess
src=open('tools/animatic.py').read()
S=eval(src[src.index('S=[')+2:src.index(']\nos.makedirs')+1])
st={};t=0
for f,d,*_ in S: st[f.split('_')[0]]=t; t+=d
T=t
A='05_audio/'
V=[('v01_papa_vm.mp3',st['01d']+0.1,1.0),('v02_masha_konkurs.mp3',st['02a']+0.2,1.08),
   ('v03_masha_pridesh.mp3',st['04a']+0.3,1.0),('v04_pavel_zvat.mp3',st['04c']+0.2,1.0),
   ('v05_masha_zhdat.mp3',st['04c']+1.8,1.0),('v06_pavel_podmenish.mp3',st['05b']+0.5,1.0),
   ('v07_final.mp3',st['07a']+0.6,1.0)]
inp=['-i','04_video/ryadom_animation.mp4','-i',A+'music.mp3'];fc=[];lab=[]
for k,(f,t0,tp) in enumerate(V):
    inp+=['-i',A+f]; ms=int(t0*1000)
    fc.append(f"[{k+2}:a]aresample=48000,aformat=channel_layouts=stereo,{'atempo=%s,'%tp if tp!=1 else ''}volume=1.6,adelay={ms}|{ms}[v{k}]")
    lab.append(f'[v{k}]')
fc.append(f"{''.join(lab)}amix=inputs={len(V)}:normalize=0,apad=whole_dur={T}[vox]")
fc.append("[vox]asplit[vx1][vx2]")
fc.append(f"[1:a]aresample=48000,aformat=channel_layouts=stereo,atrim=0:{T},afade=t=in:d=1,afade=t=out:st={T-2.5}:d=2.5,volume=0.5[mus]")
fc.append("[mus][vx1]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=400[duck]")
fc.append(f"[duck][vx2]amix=inputs=2:normalize=0,alimiter=limit=0.95,atrim=0:{T}[aout]")
subprocess.run(['ffmpeg','-y','-loglevel','error',*inp,'-filter_complex',';'.join(fc),'-map','0:v','-map','[aout]','-c:v','copy','-c:a','aac','-b:a','320k','-ar','48000','-t',str(T),'04_video/ryadom_final.mp4'],check=True)
print('final',T,st)
