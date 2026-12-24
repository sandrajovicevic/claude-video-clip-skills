#!/usr/bin/env python3
"""Details for choosing a cut. Usage: analyze.py OUTDIR VIDEO START END   (seconds; run transcribe.py first)
Prints word start times, pauses, camera cuts and detected faces (x,y,width in source pixels)."""
import sys,os,json,wave
import numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from reel import faces
if len(sys.argv)!=5:sys.exit(__doc__)
sys.stdout.reconfigure(encoding='utf-8')
out,v,a,b=sys.argv[1],sys.argv[2],float(sys.argv[3]),float(sys.argv[4])
p=os.path.join(out,os.path.splitext(os.path.basename(v))[0])
print('WORDS',' '.join(f'{w}@{s:.2f}' for w,s,e in json.load(open(p+'.json',encoding='utf-8')) if a<=s<=b))
w=wave.open(p+'.wav');w.setpos(int(a*16000));x=np.frombuffer(w.readframes(int((b-a)*16000)),np.int16).astype(float)
r=np.array([np.sqrt(np.mean(x[i:i+480]**2)) for i in range(0,len(x)-480,480)]);q=r<np.median(r)*.22;i=0;S=[]
while i<len(q):
    j=i
    while j<len(q) and q[j]:j+=1
    if j-i>=6:S.append(f'{a+i*.03:.2f}-{a+j*.03:.2f}')
    i=max(j,i+1)
print('PAUSES',' '.join(S))
F,cuts=faces(v,a,b-a)
print('CAMERA CUTS',' '.join(f'{t:.2f}' for t in cuts) or 'none')
for t,q in F[::5]:print(f'{t:.2f}',q)
