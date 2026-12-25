"""Threads with small stacks, wrong types, errors in callbacks, memory that must not grow.

usage: robust.py
"""
from hostile import *
def rss(): return int(os.popen("ps -o rss= -p %d"%os.getpid()).read())//1024
print("== threads")
for sz in (0,512*1024,256*1024):
    threading.stack_size(sz); res=[]
    def work(k):
        R=random.Random(k); s=specs[k%3]; md=make(B,s); o=make(O,s)
        for p in wrapdeep: go(B,md,s,p)
        for _ in range(150):
            d=gen(R,s); res.append(go(B,md,s,d)==go(O,o,s,d) if sz==0 else bool(go(B,md,s,d)) or 1)
    ts=[threading.Thread(target=work,args=(k,)) for k in range(8)]
    [t.start() for t in ts]; [t.join() for t in ts]; print(sz,len(res),all(res))
threading.stack_size(0)
print("== shared instance"); md=mistune_blood.html; exp=mistune.html("# a\n\n* b *c*\n"*50); ok=[]
ts=[threading.Thread(target=lambda:[ok.append(md("# a\n\n* b *c*\n"*50)==exp) for _ in range(300)]) for _ in range(8)]; [t.start() for t in ts]; [t.join() for t in ts]; print(len(ok),all(ok))
print("== wrong types")
for x in (b"a",3,1.5,[],{},object,"",None,bytearray(b"x")):
    r=[]
    for ns in(mistune,mistune_blood):
        try: r.append(ns.html(x))
        except Exception as e: r.append((type(e).__name__,str(e)))
    print("same" if r[0]==r[1] else "DIFF",repr(x)[:20],*([] if r[0]==r[1] else r))
print("== errors from callbacks")
def boom(i,m,st): raise KeyError("x")
md=mistune_blood.create_markdown(); md.inline.register("boom","!!",boom); md.block.register("bb","^%%",boom)
for t in("a !! b","%%","> %%\n","- a\n  !!"):
    try: md(t); print("no error?")
    except KeyError as e: print("KeyError",e,end=" ")
print(md("fine"))
class Str(str): pass
print(mistune_blood.html(Str("a *b*")), end="")
print("== leaks"); R=random.Random(5); docs=[gen(R,specs[1]) for _ in range(500)]; ms=[make(B,s) for s in specs]
gc.collect()
for rnd in range(6):
    for d in docs*3:
        for m,s in zip(ms,specs): go(B,m,s,d)
        try: md("%%")
        except KeyError: pass
    gc.collect(); print(rss(),end=" ")
print()
