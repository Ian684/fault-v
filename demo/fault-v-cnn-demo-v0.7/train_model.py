"""Optional reproducible synthetic-data training; numpy required only to retrain."""
import json
from pathlib import Path
import numpy as np
NAMES=['正常運轉','機械不平衡','機械鬆動','衝擊異常']
FILTERS=np.array([[4,4,8,8,4,4],[-6,-6,0,0,6,6],[-5,-5,10,10,-5,-5]],dtype=np.int64)
def signal(rng,c):
    t=np.arange(10)*2*np.pi/10; phase=rng.uniform(-np.pi,np.pi); x=t+phase
    if c==0:a,b=25*np.sin(x),25*np.cos(x)
    elif c==1:a,b=92*np.sin(x),82*np.cos(x)
    elif c==2:a,b=30*np.sin(x)+65*np.sin(2*x),30*np.cos(x)+65*np.cos(2*x)
    else:
        a,b=12*np.sin(x),12*np.cos(x); j=rng.integers(0,10);a[j]+=105;b[j]-=90;a[(j+1)%10]-=75;b[(j+1)%10]+=90
    return np.clip(np.rint(np.stack([a,b],axis=1)+rng.normal(0,3,(10,2))),-128,127).astype(np.int64).reshape(-1)
def feat(x):
    raw=np.array([FILTERS@x[n*2:n*2+6] for n in range(8)])
    return np.clip((np.abs(raw)+8)//16*np.sign(raw),0,127).reshape(-1)
def data(seed,n):
    rng=np.random.default_rng(seed); y=np.repeat(np.arange(4),n); xs=np.array([signal(rng,int(c)) for c in y]); return xs,y,np.array([feat(x) for x in xs])
def main():
    x,y,f=data(42,700); tx,ty,tf=data(2026,250); z=f/64; rng=np.random.default_rng(314); w=rng.normal(0,.01,(24,4)); b=np.zeros(4); one=np.eye(4)[y]
    for _ in range(1200):
        s=z@w+b;s-=s.max(axis=1,keepdims=True);p=np.exp(s);p/=p.sum(axis=1,keepdims=True);d=(p-one)/len(y);w-=.35*(z.T@d+.002*w);b-=.35*d.sum(axis=0)
    scale=min(12,120/max(abs(w).max(),1e-9)); qw=np.clip(np.rint(w*scale),-128,127).astype(int);qb=np.rint(b*scale*64).astype(int)
    raw=tf@qw+qb; logits=np.clip((np.abs(raw)+32)//64*np.sign(raw),-128,127);pred=logits.argmax(axis=1); acc=float(np.mean(pred==ty));print('heldout synthetic accuracy',acc, 'weights',qw.min(),qw.max(), 'bias',qb)
    examples=[]
    for c in range(4):
        # Select one correct, nonsaturated held-out illustration with a clear margin.
        eligible=np.where((ty==c)&(pred==c)&(np.max(np.abs(logits),axis=1)<120))[0]; margins=np.sort(logits[eligible],axis=1);j=int(eligible[np.argmax(margins[:,-1]-margins[:,-2])]); print(c,logits[j]);examples.append(dict(id=c,label=NAMES[c],input=tx[j].tolist()))
    out=dict(conv_weights=FILTERS.tolist(),conv_bias=[0]*3,conv_scale=[1,4],fc_weights=qw.T.tolist(),fc_bias=qb.tolist(),fc_scale=[1,6],examples=examples,training=dict(method='fixed Conv1D filters + trained dense softmax, integer quantization',train_count=len(y),heldout_count=len(ty),heldout_correct=int(np.sum(pred==ty)),heldout_accuracy=acc,examples='selected correctly classified held-out synthetic examples; not independent accuracy evidence'))
    Path(__file__).with_name('model.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
if __name__=='__main__':main()
