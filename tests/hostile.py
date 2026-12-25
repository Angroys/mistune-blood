"""Inputs made to be slow or deep, mistune against mistune_blood.

usage: hostile.py [LENGTH]
"""
from compare import *
import threading, gc, resource
sys.setrecursionlimit(1000)
N=int(sys.argv[1]) if len(sys.argv)>1 else 20000
pats=["*","_","**a","*a_","[","![","]","[a](","[a][","`","`a``b","<","<a ","<!--","\\","&","&#","~~a","==a","^a","~a","^^","$","$a$1","> ","- ","1. ","    ","\t","#","|","|a","a|b\n-|-\n","[^1]","[a]: b\n","[^1]: x\n",">!","!<","\n","\r"," ","\0","http://a","<a@b","*[a]: b\n","a\n: b\n","[a(b)]","- [ ] ","  \n","\\\n","<div>\n","</","(",")","\"","漢","\U0001f600","\ud800","> - ","* > ","- - ","```\n","~~~","$$","$$\n","- a\n\n","a\n===\n","[a](<","[[a](b)](c)","*a **b ","![[","_ "," *","]]("]
wrapdeep=[("> "*400+"a"),"".join("  "*i+"- a\n" for i in range(300)),"["*5000+"a"+"](b)"*5000,"*"*3000+"a"+"*"*3000,"![" *2000+"](a)"*2000,"~~"*3000+"a"]
specs=[dict(spec(random.Random(0)),ps=ps,lv=20,hard=False,esc=e,rend=r,tiq=False,dirs=[],toc=False,ub=None,ubq=False,ui=ui,wb=wb,wi=[],drop=[],dropi=[],shuf=0,hook=False,env=False,ptext=False,entry="parse",sc=True,uib=None) for ps,e,r,ui,wb in (([],True,"html",[],[]),(allp,False,"html",[],[]),(allp,True,"ast",["name"],["list"]))]
bad=0; slow=[]
for si,s_ in enumerate(specs):
    a,b=make(O,s_),make(B,s_)
    for p in pats+wrapdeep:
        d=p*(N//len(p)) if len(p)<30 else p
        t=time.perf_counter(); h=go(B,b,s_,d); t1=time.perf_counter()-t
        w=go(O,a,s_,d); t2=time.perf_counter()-t-t1
        if w!=h: bad+=1; print("BAD",si,ascii(p[:20]),ascii(w)[:200],ascii(h)[:200])
        if t1>.5 or t1>2*t2+.02: slow.append((si,p[:12],round(t1,3),round(t2,3)))
print("hostile bad",bad,"of",3*(len(pats)+len(wrapdeep))); print("slow (blood s, orig s)",*slow,sep="\n ")
