#!/usr/bin/env python3
"""Do the captions say what was said, and are the sentences whole?
  verify.py project.json WORKDIR [captions.srt]
WORKDIR holds the word files written by transcribe.py. Run this before rendering.
PROBLEM = a word differs from the speech, or a cut falls inside a sentence. REVIEW = a person or Claude should look.
Exit code 1 if there is any PROBLEM. In project.json:
  "approximate": true      the speech model does not know this language (Serbian): everything becomes REVIEW
  "reviewed": "reason"     on a segment: someone checked it against the recording, so its problems become REVIEW"""
import sys,os,json,re,subprocess,unicodedata,wave
from difflib import SequenceMatcher
import numpy as np
END=re.compile(r'[.?!\u2026]["\'\u201d\u201c\u00bb)]*$')
def norm(t):
    t=unicodedata.normalize('NFKD',t.lower().replace('\u0111','dj').replace('\u00df','ss'))
    t=''.join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"['\u2019]",'',t)
def split(t):return re.findall(r'[^\W_]+',norm(t))
def sim(a,b):
    f=lambda s:s.replace('ije','e').replace('je','e')   # Croatian and Serbian spelling of the same word
    return SequenceMatcher(None,f(a),f(b),autojunk=False).ratio()
def words(work,src):
    b=os.path.join(work,os.path.splitext(os.path.basename(src))[0])
    if not os.path.exists(b+'.json'):sys.exit(f'{b}.json is missing: run transcribe.py {work} {src}')
    if not os.path.exists(b+'.wav'):subprocess.run(['ffmpeg','-v','error','-y','-i',src,'-vn','-ac','1','-ar','16000',b+'.wav'],check=True)
    w=wave.open(b+'.wav');x=np.frombuffer(w.readframes(w.getnframes()),np.int16).astype(float);w.close()
    return json.load(open(b+'.json',encoding='utf-8')),x
def segment(s,W,x,approx):
    """[(level, message)]"""
    out=[];a,b=s['start'],s['end'];add=lambda l,m:out.append((l,m))
    I=[i for i,w in enumerate(W) if a-.1<=w[1]<b-.02]
    if not I:return [('PROBLEM','no speech found in this segment')]
    said=[W[i] for i in I];near=lambda i,j:' '.join(w[0] for w in W[max(0,i):j])
    # whole sentences
    if I[0]>0 and not END.search(W[I[0]-1][0]):add('PROBLEM',f'starts inside a sentence: "{near(I[0]-4,I[0])} [CUT] {near(I[0],I[0]+4)}"')
    if not END.search(said[-1][0]):add('PROBLEM',f'ends inside a sentence: "{near(I[-1]-3,I[-1]+1)} [CUT] {near(I[-1]+1,I[-1]+5)}"')
    r=lambda t,d:float(np.sqrt(np.mean(x[max(0,int(t*16000)):int((t+d)*16000)]**2))) if int((t+d)*16000)>max(0,int(t*16000)) and int(t*16000)<len(x) else 0.
    loud=np.median([r(t,.06) for t in np.arange(a,b-.06,.06)])
    for n,t in (('start',a),('end',b-.06)):
        if r(t,.06)>loud*.8:add('REVIEW',f'the {n} of the cut is not in a pause')
    # caption words against spoken words
    C=[(q,c) for c,(t,txt) in enumerate(s['cues']) for q in split(txt)];S=[(q,w[1]) for w in said for q in split(w[0])]
    c=[q for q,_ in C];v=[q for q,_ in S];at={};close=0
    for op,i0,i1,j0,j1 in SequenceMatcher(None,c,v,autojunk=False).get_opcodes():
        if op=='equal':
            for k in range(i1-i0):at[i0+k]=S[j0+k][1]
            continue
        p,q=''.join(c[i0:i1]),''.join(v[j0:j1])
        if p==q:continue
        A,B=' '.join(c[i0:i1]),' '.join(v[j0:j1]);dp,dq=re.findall(r'\d+',p),re.findall(r'\d+',q)
        if dp or dq:
            if dp and dq and dp!=dq:add('PROBLEM',f'number: caption "{A}", speech "{B}"')
            else:add('REVIEW',f'number written differently: caption "{A}", speech "{B}"')
        elif not p:add('PROBLEM',f'left out of the captions: "{B}" (after "{" ".join(c[max(0,i0-3):i0])}")')
        elif not q:add('PROBLEM',f'in the captions but not heard: "{A}"')
        elif sim(p,q)>=(.8 if approx else .9):
            if approx:close+=1
            else:add('REVIEW',f'spelling: caption "{A}", speech "{B}"')
        else:add('PROBLEM',f'caption "{A}", speech "{B}"')
    if close:add('NOTE',f'{close} small spelling differences not listed')
    # captions appear when the words are spoken
    first={}
    for i,(_,k) in enumerate(C):first.setdefault(k,i)
    for k,i in first.items():
        if i in at and abs(at[i]-s['cues'][k][0])>.7:add('REVIEW',f'caption "{s["cues"][k][1]}" is {s["cues"][k][0]-at[i]:+.1f} s from the speech')
    return out
def main(a):
    P=json.load(open(a[0],encoding='utf-8'));base=os.path.dirname(os.path.abspath(a[0]));n={'PROBLEM':0,'REVIEW':0,'NOTE':0};cache={}
    ap=P.get('approximate',False)
    def show(l,m):n[l]+=1;print(f'  {l}: {m}')
    for k,s in enumerate(P['segments']):
        src=os.path.join(base,s['src'])
        if src not in cache:cache[src]=words(a[1],src)
        R=segment(s,*cache[src],ap);print(f'segment {k} {s["start"]}-{s["end"]}:','' if R else 'ok')
        if s.get('reviewed'):print('  reviewed:',s['reviewed'])
        for l,m in R:show('REVIEW' if l=='PROBLEM' and (ap or s.get('reviewed')) else l,m)
    if len(a)==3:
        t=' '.join(' '.join(b.split('\n')[2:]) for b in re.split(r'\n\s*\n',open(a[2],encoding='utf-8-sig').read().replace('\r','').strip()))
        if t.split()!=' '.join(c[1] for s in P['segments'] for c in s['cues']).split():show('PROBLEM',f'{a[2]} differs from the captions in project.json')
    if n['PROBLEM']:print(f'NOT VERIFIED: {n["PROBLEM"]} problems, {n["REVIEW"]} to review');return 1
    print(f'NO PROBLEMS FOUND, {n["REVIEW"]} to review by hand' if n['REVIEW'] else 'VERIFIED against the speech model');return 0
if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if len(sys.argv) not in(3,4):sys.exit(__doc__)
    sys.exit(main(sys.argv[1:]))
