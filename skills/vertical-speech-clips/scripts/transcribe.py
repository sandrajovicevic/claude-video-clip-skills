#!/usr/bin/env python3
"""Word-timed transcription. Usage: transcribe.py OUTDIR VIDEO [VIDEO...]
Writes OUTDIR/<stem>.wav and OUTDIR/<stem>.json ([[word,start,end],...]) and prints timed lines.
Model: Parakeet TDT 0.6b v3 (25 European languages, language auto-detected). Downloaded once from GitHub."""
import sys,os,json,wave,subprocess,tarfile
import numpy as np
NAME='sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8'
CACHE=os.path.expanduser('~/.cache/vertical-speech-clips');M=os.path.join(CACHE,NAME)
def model():
    import sherpa_onnx
    if not os.path.exists(M+'/tokens.txt'):
        os.makedirs(CACHE,exist_ok=True);t=M+'.tar.bz2'
        subprocess.run(['curl','-sSLf','-o',t,f'https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/{NAME}.tar.bz2'],check=True)
        with tarfile.open(t) as z:z.extractall(CACHE)
        os.remove(t)
    return sherpa_onnx.OfflineRecognizer.from_transducer(encoder=M+'/encoder.int8.onnx',decoder=M+'/decoder.int8.onnx',joiner=M+'/joiner.int8.onnx',tokens=M+'/tokens.txt',num_threads=os.cpu_count() or 2,model_type='nemo_transducer')
def words(r,x,sr=16000):
    W=[];T=len(x)/sr;c=0.0
    while c<T-.3:
        e=min(c+20,T)
        if e<T: # cut the chunk at the quietest moment in its last 6 s
            e=min((float(np.mean(x[int(t*sr):int((t+.2)*sr)]**2)),t) for t in np.arange(e-6,e-.2,.05))[1]+.1
        s=r.create_stream();s.accept_waveform(sr,x[int(c*sr):int(e*sr)]);r.decode_stream(s)
        for t,ts in zip(s.result.tokens,s.result.timestamps):
            if t[0] in ' \u2581' or not W:W.append([t.strip(' \u2581'),round(c+ts,2),round(c+ts+.08,2)])
            else:W[-1][0]+=t;W[-1][2]=round(c+ts+.08,2)
        c=e
    return W
if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if len(sys.argv)<3:sys.exit(__doc__)
    out=sys.argv[1];os.makedirs(out,exist_ok=True);r=model()
    for v in sys.argv[2:]:
        b=os.path.join(out,os.path.splitext(os.path.basename(v))[0])
        subprocess.run(['ffmpeg','-v','error','-y','-i',v,'-vn','-ac','1','-ar','16000',b+'.wav'],check=True)
        w=wave.open(b+'.wav');x=np.frombuffer(w.readframes(w.getnframes()),np.int16).astype(np.float32)/32768
        W=words(r,x);json.dump(W,open(b+'.json','w',encoding='utf-8'),ensure_ascii=False);print('\n##',b)
        i=0
        while i<len(W):
            j=i
            while j<len(W) and W[j][1]-W[i][1]<8:j+=1
            print(f'{W[i][1]:7.2f} '+' '.join(q[0] for q in W[i:j]));i=j
