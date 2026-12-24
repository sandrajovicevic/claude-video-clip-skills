#!/usr/bin/env python3
"""Vertical clip builder.
  reel.py stills  project.json OUTDIR                contact sheets, one frame per caption (check first)
  reel.py render  project.json OUTDIR                OUTDIR/clean.mp4 (label, no captions) + OUTDIR/captions.srt
  reel.py burn    OUTDIR/clean.mp4 X.srt OUT.mp4     burn any SRT (original or translated) in the reel style
  reel.py check   project.json VIDEO.mp4             length and audio sync of every segment
project.json is described in SKILL.md."""
import sys,os,json,re,subprocess,wave
import cv2,numpy as np
from PIL import Image,ImageDraw,ImageFont
W,H,FPS,SR=1080,1920,25,48000
def probe(v):
    s=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height','-of','json',v]))['streams'][0]
    return s['width'],s['height']
FONT=os.environ.get('REEL_FONT') or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),'fonts','Montserrat.ttf')
def font(size,weight):
    f=ImageFont.truetype(FONT,size)
    try:f.set_variation_by_axes([weight])
    except OSError:pass   # REEL_FONT may be a font with one weight
    return f
def glyphs(texts):
    """Stop if the font would draw empty boxes, for example for Greek."""
    f=font(64,800);k=lambda c:(f.getmask(c).size,bytes(f.getmask(c)));box=k('\U0010ffff')
    bad=sorted(c for c in set(''.join(texts)) if not c.isspace() and k(c)==box)
    if bad:sys.exit(f"{os.path.basename(FONT)} has no letters for: {' '.join(bad)}. Set REEL_FONT to a font file that has them, such as DejaVuSans-Bold.ttf")
def wrap(t,f,mx=930):
    w=t.split();L=lambda l:max(map(f.getlength,l))
    if f.getlength(t)<=mx or len(w)<2:return [t]
    two=min(([' '.join(w[:i]),' '.join(w[i:])] for i in range(1,len(w))),key=L)
    if L(two)<=mx or len(w)<3:return two
    return min(([' '.join(w[:i]),' '.join(w[i:j]),' '.join(w[j:])] for i in range(1,len(w)-1) for j in range(i+1,len(w))),key=L)
def premul(im):
    a=np.asarray(im).astype(np.uint16);al=a[...,3:]
    return (a[...,:3]*al//255).astype(np.uint8),(255-al).astype(np.uint8).repeat(3,2)
def lay(m,ov,y0,y1):
    m[y0:y1]=cv2.add(cv2.multiply(m[y0:y1],ov[1][y0:y1],scale=1/255),ov[0][y0:y1])
def label(t,sub):
    im=Image.new('RGBA',(W,H),(0,0,0,0));d=ImageDraw.Draw(im);A,B=font(50,800),font(32,600)
    if t or sub:
        d.rounded_rectangle((50,150,106+max(A.getlength(t),B.getlength(sub)),284 if sub else 240),18,fill=(0,0,0,170))
        d.text((78,164),t,font=A,fill='white')
        if sub:d.text((78,228),sub,font=B,fill=(225,225,225,255))
    return premul(im)
def caption(lines):
    im=Image.new('RGBA',(W,H),(0,0,0,0));d=ImageDraw.Draw(im);f=font(64,800);y=1400-len(lines)*42
    for l in lines:d.text((W//2,y),l,font=f,fill='white',anchor='ma',stroke_width=7,stroke_fill='black');y+=84
    return premul(im)
def faces(v,a,dur):
    """[(t,[(cx,cy,w),...])] every 0.2 s, plus camera cut times."""
    sw,sh=probe(v);h=540;w=int(round(sw*h/sh/2)*2);z=sh/h
    c=cv2.CascadeClassifier(cv2.data.haarcascades+'haarcascade_frontalface_default.xml')
    if c.empty():sys.exit('face model missing: pip install "opencv-python-headless<5"')
    p=subprocess.Popen(['ffmpeg','-v','error','-ss',str(a),'-t',str(dur),'-i',v,'-vf',f'fps={FPS},scale={w}:{h}','-f','rawvideo','-pix_fmt','gray','-'],stdout=subprocess.PIPE)
    F=[];cuts=[];prev=None;n=0
    while len(d:=p.stdout.read(w*h))==w*h:
        g=np.frombuffer(d,np.uint8).reshape(h,w);s=cv2.resize(g,(96,54),interpolation=cv2.INTER_AREA).astype(int)
        if prev is not None and abs(s-prev).mean()>18:cuts.append(round(a+n/FPS,2))
        prev=s
        if n%5==0:F.append((round(a+n/FPS,2),[(int((X+Y2/2)*z),int((Y+Q/2)*z),int(Y2*z)) for X,Y,Y2,Q in c.detectMultiScale(g,1.1,5,minSize=(60,60))]))
        n+=1
    p.wait();return F,cuts
def track(s,n):
    """Smoothed crop centre per frame. s['x'] fixes the centre; s['face'] narrows which face is the speaker."""
    sw,sh=probe(s['src'])
    if 'x' in s:return np.full(n,float(s['x']))
    o=s.get('face',{});a=s['start'];x0,x1=o.get('x',[0,sw]);y0,y1=o.get('y',[0,sh]);mn=o.get('min_w',.2*sh);jump=o.get('max_jump',.25*sh)
    F,cuts=faces(s['src'],a,n/FPS)
    if cuts:print('  WARNING camera cut inside segment at',cuts)
    t=[];X=[];p=None;miss=0
    for tt,q in F:
        q=[z for z in q if z[2]>=mn and x0<=z[0]<=x1 and y0<=z[1]<=y1]
        if q:
            z=max(q,key=lambda z:z[2]-(abs(z[0]-p)*.4 if p is not None else 0))
            if p is None or abs(z[0]-p)<=jump or miss>10:p=z[0];t.append(tt);X.append(p);miss=0;continue
        miss+=1
    if not t:sys.exit(f"no usable face in {s['src']} from {a}; loosen 'face' or set 'x'")
    print(f'  face found in {len(t)}/{len(F)} samples')
    r=1 if o.get('fast') else 3;g=10 if o.get('fast') else 22
    X=[np.median(X[max(0,i-r):i+r+1]) for i in range(len(X))]
    y=np.interp(a+np.arange(-75,n+75)/FPS,t,X);K=np.exp(-.5*(np.arange(-60,61)/g)**2);K/=K.sum()
    return np.convolve(y,K,'same')[75:75+n]
def load(p):
    P=json.load(open(p,encoding='utf-8'));base=os.path.dirname(os.path.abspath(p))
    for i,s in enumerate(P['segments']):
        s['src']=os.path.join(base,s['src']);s['n']=round((s['end']-s['start'])*FPS)
        t=[c[0] for c in s['cues']]
        if t!=sorted(t) or t and (t[0]<s['start']-.2 or t[-1]>=s['end']):sys.exit(f'segment {i}: cue times must be ordered and inside the segment')
    glyphs([P.get('sublabel','')]+[s.get('label','') for s in P['segments']]+[c[1] for s in P['segments'] for c in s['cues']])
    return P
def frames(s,want=None):
    """Yield (i, cropped 1080x1920 RGB frame with fades)."""
    sw,sh=probe(s['src']);n=s['n'];xs=track(s,n);z=H/sh;cw=W/z
    if cw>sw:sys.exit(s['src']+' is narrower than 9:16')
    p=subprocess.Popen(['ffmpeg','-v','error','-ss',str(s['start']),'-i',s['src'],'-vf',f'fps={FPS}','-frames:v',str(n),'-f','rawvideo','-pix_fmt','rgb24','-'],stdout=subprocess.PIPE)
    for i in range(n):
        d=p.stdout.read(sw*sh*3)
        if len(d)<sw*sh*3:sys.exit(f"{s['src']} ends before {s['end']}")
        if want is not None and i not in want:continue
        x0=min(max(xs[i]-cw/2,0),sw-cw)
        m=cv2.warpAffine(np.frombuffer(d,np.uint8).reshape(sh,sw,3),np.float32([[z,0,-x0*z],[0,z,0]]),(W,H),flags=cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE)
        fd=min(1,(i+1)/5,(n-i)/5)
        yield i,(cv2.convertScaleAbs(m,alpha=fd) if fd<1 else m)
    p.wait()
def times(s):
    t=[max(0,c[0]-.06-s['start']) for c in s['cues']]
    if t:t[0]=0
    return t+[s['n']/FPS]
def encoder(out,audio,crf):
    return subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-i',audio,'-map','0:v','-map','1:a','-vf','scale=out_color_matrix=bt709:out_range=tv','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-c:v','libx264','-preset','veryfast','-crf',str(crf),'-pix_fmt','yuv420p','-c:a','aac','-b:a','160k','-movflags','+faststart',out],stdin=subprocess.PIPE)
def soundtrack(P,out):
    A=[]
    for s in P['segments']:
        d=s['n']/FPS
        r=subprocess.run(['ffmpeg','-v','error','-ss',str(s['start']),'-t',str(d),'-i',s['src'],'-vn','-af',f'loudnorm=I=-16:TP=-1.5,aresample={SR},afade=t=in:d=0.04,afade=t=out:st={d-.06}:d=0.06','-ac','2','-f','s16le','-'],stdout=subprocess.PIPE,check=True)
        x=np.frombuffer(r.stdout,np.int16).reshape(-1,2);n=round(d*SR)   # exact length, or sound drifts from picture
        A.append(np.vstack([x,np.zeros((max(0,n-len(x)),2),np.int16)])[:n])
    w=wave.open(out,'w');w.setparams((2,2,SR,0,'NONE',''));w.writeframes(np.vstack(A).tobytes());w.close()
def ts(x):
    m=round(x*1000);return f'{m//3600000:02}:{m//60000%60:02}:{m//1000%60:02},{m%1000:03}'
def stills(P,out):
    f=font(64,800);S=[]
    for k,s in enumerate(P['segments']):
        print('segment',k,flush=True);t=times(s);lb=label(s.get('label',''),P.get('sublabel',''))
        want={int((t[i]+t[i+1])/2*FPS):c[1] for i,c in enumerate(s['cues'])}
        for i,m in frames(s,want):
            lay(m,lb,140,300);lay(m,caption(wrap(want[i],f)),1200,1600);S.append(cv2.resize(m,(216,384),interpolation=cv2.INTER_AREA))
    while len(S)%9:S.append(np.zeros((384,216,3),np.uint8))
    for p in range(0,len(S),36):
        q=S[p:p+36];o=f'{out}/sheet{p//36}.jpg';cv2.imwrite(o,np.vstack([np.hstack(q[i:i+9]) for i in range(0,len(q),9)])[...,::-1]);print(o)
def render(P,out):
    f=font(64,800);T=0;R=[]
    for s in P['segments']:
        t=times(s)
        for i,c in enumerate(s['cues']):R.append(f'{len(R)+1}\n{ts(T+t[i])} --> {ts(T+t[i+1]-.01)}\n'+'\n'.join(wrap(c[1],f))+'\n')
        T+=s['n']/FPS
    open(out+'/captions.srt','w',encoding='utf-8').write('\n'.join(R))
    soundtrack(P,out+'/sound.wav');e=encoder(out+'/clean.mp4',out+'/sound.wav',16)
    for k,s in enumerate(P['segments']):
        print('segment',k,s['n']/FPS,'s',flush=True);lb=label(s.get('label',''),P.get('sublabel',''))
        for i,m in frames(s):lay(m,lb,140,300);e.stdin.write(m.tobytes())
    e.stdin.close()
    if e.wait():sys.exit('encode failed')
    print(f'{out}/clean.mp4 {T:.2f} s')
def burn(v,srt,out):
    f=font(64,800);C=[];sec=lambda t:sum(float(a)*b for a,b in zip(t.replace(',','.').split(':'),(3600,60,1)))
    for b in re.split(r'\n\s*\n',open(srt,encoding='utf-8-sig').read().replace('\r','').strip()):
        l=b.split('\n');a,z=l[1].split(' --> ');L=wrap(' '.join(l[2:]),f)
        if len(L)>3 or max(map(f.getlength,L))>1000:print('  TOO LONG:',' '.join(l[2:]))
        n=len(' '.join(L))/max(.1,sec(z)-sec(a))
        if n>22:print(f'  FAST ({n:.0f} chars/s):',' '.join(L))
        C.append((sec(a),sec(z),L))
    glyphs(l for c in C for l in c[2])
    if probe(v)!=(W,H):sys.exit('burn expects a 1080x1920 video')
    p=subprocess.Popen(['ffmpeg','-v','error','-i',v,'-f','rawvideo','-pix_fmt','rgb24','-'],stdout=subprocess.PIPE);e=encoder(out,v,19);n=j=0;cur=None
    while len(d:=p.stdout.read(W*H*3))==W*H*3:
        t=n/FPS+1e-6;n+=1
        while j<len(C) and C[j][1]<=t:j+=1
        if j<len(C) and C[j][0]<=t:
            if cur!=j:ov=caption(C[j][2]);cur=j
            m=np.frombuffer(d,np.uint8).reshape(H,W,3).copy();lay(m,ov,1200,1600);d=m.tobytes()
        e.stdin.write(d)
    e.stdin.close()
    if e.wait():sys.exit('encode failed')
    print(out)
def check(P,v):
    g=lambda *a:np.frombuffer(subprocess.check_output(['ffmpeg','-v','error',*a,'-vn','-ac','1','-ar','16000','-f','s16le','-']),np.int16).astype(float)
    o=g('-i',v);T=0;ok=True
    for k,s in enumerate(P['segments']):
        d=s['n']/FPS;l=min(3,d*.5);x=g('-ss',str(s['start']+d*.25),'-t',str(l),'-i',s['src']);b=max(0,int((T+d*.25-1)*16000));lead=T+d*.25-b/16000
        y=o[b:b+int((l+2)*16000)];n=len(x)+len(y);c=np.fft.irfft(np.fft.rfft(y,n)*np.conj(np.fft.rfft(x,n)),n)[:32000]
        off=np.argmax(c)/16000-lead;ok&=abs(off)<.045;print(f'segment {k} at {T:.2f}: sound offset {off:+.3f} s');T+=d
    dur=subprocess.check_output(['ffprobe','-v','error','-show_entries','stream=codec_type,duration','-of','csv=p=0',v],text=True).split()
    print('expected',round(T,2),'streams',dur,'SYNC OK' if ok else 'SYNC PROBLEM')
    if not ok:sys.exit(1)
if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8');a=sys.argv[1:]
    if len(a)==3 and a[0] in('stills','render'):os.makedirs(a[2],exist_ok=True);{'stills':stills,'render':render}[a[0]](load(a[1]),a[2])
    elif len(a)==4 and a[0]=='burn':burn(*a[1:])
    elif len(a)==3 and a[0]=='check':check(load(a[1]),a[2])
    else:sys.exit(__doc__)
