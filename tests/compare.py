"""Random documents, random configurations and rules written in Python: mistune against mistune_blood.

usage: compare.py SEED SECONDS
"""
import sys, os, tempfile, random, time, importlib, re, warnings
H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,os.path.dirname(H))
warnings.simplefilter("ignore")
import mistune, mistune_blood
import atexit, shutil; TMP=tempfile.mkdtemp(prefix="mistune_blood_"); atexit.register(shutil.rmtree,TMP,True)
class NS:
    def __init__(s,n): s.n=n
    def __call__(s,p=""): return importlib.import_module(s.n+p)
O,B=NS("mistune"),NS("mistune_blood")
allp=["strikethrough","mark","insert","superscript","subscript","footnotes","table","url","abbr","def_list","math","ruby","task_lists","spoiler"]
A=["*","_","**","__","***","`","``","```","~","~~","~~~","==","^","^^","[","]","(",")","![","](","][","]: ","[^1]","[^1]: ","[a]","[a]: /u","[a]: <x y> 'T'","*[HTML]: ","*[a]: b","HTML","<","</",">","<a ","<a>","</a>","<!--","-->","<?","?>","<![CDATA[","]]>","<!A ","<div>","</div>","<pre>","</pre>","<script","<b x=1 y='2' z=\"3\"/>","<a@example.com>","<http://x.y/z>","http://a.b/c.","https://x","\\","\\*","\\[","&","&amp;","&#","&#35;","&copy","&copy;","#","# ","## ","#######","- ","* ","+ ","1. ","1) ","2. ","10. ","-","--","---","===","=","> ",">",">! ","! ","!<",">!","|","| ","|---|---|","a|b","-|-",":-:|--:",": ",":   ","$","$$","$`","`$","{","\n","\n","\n","\n\n","\n\n","\n\n\n"," ","  ","   ","    ","     ","\t","\t\t","\r","\r\n","\v","\f","\x1c","\x85","\u3000","\u00a0","\u2028","a","b","c","foo","bar","x","é","ß","K","漢(kan)","[漢(kan)]","\u0661","\u0661. ","\u00b2","\ufeff","\0","\x7f","\ud800","\U0001f600","[ ] ","[x] ","- [ ] a","'",'"',"'t'",'"t"',"%41","%","javascript:","data:image/png;",".",",",":",";","!","?","@","+","0","1","9","  \n","\\\n","&lt;","İ","ﬁ"]
D=[".. note:: T *x*\n   :class: c\"d\n\n   body\n",".. image:: a.png\n   :alt: x\n   :width: 10px\n   :height: 5\n   :align: left\n   :target: javascript:x\n",".. figure:: f.png\n   :figwidth: 10%\n   :figclass: k\n   :align: top\n\n   cap\n\n   leg\n",".. toc:: T\n   :max-level: 2\n",".. toc::\n   :collapse:\n   :min-level: x\n",".. include:: inc.md\n",".. include:: inc.txt\n   :a: b\n",".. include:: ../x\n",".. foo:: b\n",".. tip::\n","```{note} T\n:class: z\n\nbody\n```\n","````{tip}\n","```{toc}\n```\n",":::{note} a\n",":::\n","::::{warning}\n","::::\n","```{figure} u\nc\n```\n","   ","\n","@@ x\n","@@q > a\n","%%%","%z%","{{","}}","{{a *b*}}",":smile:","@me","§","§§"]
def gen(R,spec):
    al=A+D*3 if spec["dirs"] or R.random()<.3 else A+D[-11:]
    if R.random()<.5: al=R.sample(al,R.choice([3,6,10,20]))+["\n"," ","a"]
    return "".join(R.choice(al) for _ in range(R.choice([1,3,6,10,20,40])))
# rules of a user's own; `ns` only for its helpers
def u_block(block,m,state):
    t=m.group("u_text")
    if t.startswith("n"): return None
    if t.startswith("q"):
        c=state.child_state(t[1:].strip()+"\n"+state.src[m.end()+1:m.end()+9]); block.parse(c,block.block_quote_rules)
        state.append_token({"type":"block_quote","children":c.tokens}); return m.end()+1
    if t.startswith("p"): state.add_paragraph(t+"\n"); return m.end()+1
    if t.startswith("m"):
        if state.tokens: state.tokens[-1]=dict(state.tokens[-1]); 
        state.append_token({"type":"u","raw":t}); return m.end()
    state.append_token({"type":"u","raw":t,"attrs":{"d":state.depth()}}); return m.end()+1
def u_inline(inline,m,state):
    if m.group("u_name")=="z": return None
    state.append_token({"type":"ui","raw":m.group("u_name"),"attrs":{"l":state.in_link,"i":state.in_image,"n":len(state.brackets)}}); return m.end()
def u_nest(inline,m,state):
    if state.depth>=inline.max_nested_level:
        state.append_token({"type":"text","raw":m.group(0)}); return m.end()
    s=state.copy(); s.src=m.group("u_in"); state.append_token({"type":"emphasis","children":inline.render(s)}); return m.end()
def u_text(inline,m,state): inline.process_text("*"+m.group(0)+"*",state); return m.end()
def wrap_b(name):
    def f(block,m,state):
        n=len(state.tokens); e=getattr(block,"parse_"+name)(m,state)
        if e and len(state.tokens)>n and "attrs" in state.tokens[-1]: state.tokens[-1]["attrs"]["w"]=1
        return e
    return f
def wrap_i(name):
    def f(inline,m,state): return getattr(inline,"parse_"+name)(m,state)
    return f
BN="blank_line thematic_break indent_code fenced_code atx_heading setex_heading ref_link block_quote list block_html raw_html".split()
IN="escape codespan emphasis link link_close auto_link auto_email inline_html linebreak softbreak".split()
def spec(R):
    s=dict(ps=R.choice([[],allp,R.sample(allp,R.randrange(1,8)),R.sample(allp,R.randrange(1,4))]),lv=R.choice([20,20,20,1,2,3,5]),hard=R.random()<.3,esc=R.random()<.5,
      rend=R.choice(["html"]*4+["ast"]*3+["markdown","rst","sub","prot","proto2"]),tiq=R.random()<.3,dirs=[],toc=R.random()<.15,ub=R.choice([None]*4+["paragraph","list","blank_line","fenced_code"]),ubq=R.random()<.5,
      ui=R.sample(["name","nest","text"],R.randrange(4)) if R.random()<.35 else [],sc=R.random()<.6,uib=R.choice([None,"link","escape","codespan"]),
      wb=R.sample(BN,R.randrange(1,4)) if R.random()<.25 else [],wi=R.sample(IN,R.randrange(1,4)) if R.random()<.25 else [],
      drop=R.sample(BN,2) if R.random()<.15 else [],dropi=R.sample(IN,2) if R.random()<.15 else [],shuf=R.randrange(99) if R.random()<.15 else 0,
      hook=R.random()<.15,env=R.random()<.3,ptext=R.random()<.1,entry=R.choice(["call","parse","parse","state"]))
    if R.random()<.25: s["dirs"]=R.choice([["rst"],["fen"],["col"],["rst","fen"],["rst","col"]])
    if R.random()<.35: s.update(dirs=[],toc=False,ub=None,ui=[],wb=[],wi=[],hook=False,ptext=False)
    if s["rend"] in("ast",): s["dirs"]=[]; s["toc"]=False
    return s
def make(ns,s):
    m=ns(); rn=s["rend"]
    H_=m.HTMLRenderer
    if rn=="html": r=H_(escape=s["esc"])
    elif rn=="ast": r=None
    elif rn=="markdown": r=ns(".renderers.markdown").MarkdownRenderer()
    elif rn=="rst": r=ns(".renderers.rst").RSTRenderer()
    elif rn=="prot": r=H_(escape=s["esc"],allow_harmful_protocols=["javascript:","data:"])
    elif rn=="proto2":
        class P(H_): SAFE_PROTOCOLS=("https:",)
        r=P(escape=s["esc"])
    else:
        class S(H_):
            def link(self,text,url,title=None): return "{L"+text+"|"+url+"|"+str(title)+"}"
            def paragraph(self,text): return "P("+text+")"
            def text(self,text): return super().text(text).upper()
        r=S(escape=s["esc"])
    I_=m.InlineParser
    if s["ptext"]:
        class I_(m.InlineParser):
            def process_text(self,text,state,parse_emphasis=True):
                if "foo" in text: state.append_token({"type":"ui","raw":"F","attrs":{}}); text=text.replace("foo","*")
                super().process_text(text,state,parse_emphasis)
    b=m.BlockParser(max_nested_level=s["lv"]); i=I_(hard_wrap=s["hard"],max_nested_level=s["lv"])
    pl=[m.import_plugin(p) for p in s["ps"]]
    if s["tiq"]:
        if "table" in s["ps"]: t=ns(".plugins.table"); pl+=[t.table_in_quote,t.table_in_list]
        if "math" in s["ps"]: t=ns(".plugins.math"); pl+=[t.math_in_quote,t.math_in_list]
    d=ns(".directives")
    k=lambda:[d.Admonition(),d.TableOfContents(),d.Include(),d.Image(),d.Figure()]
    for x in s["dirs"]: pl.append(d.RSTDirective(k()) if x=="rst" else d.FencedDirective(k()) if x=="fen" else d.FencedDirective(k(),":"))
    md=m.Markdown(r,b,i,pl)
    if s["toc"] and rn!="markdown" and rn!="rst": ns(".toc").add_toc_hook(md)
    if s["ub"]:
        md.block.register("r_block",r"^ {0,3}@@(?P<u_text>[^\n]*)$",u_block,before=s["ub"])
        if s["ubq"]: md.block.insert_rule(md.block.block_quote_rules,"r_block",before="list"); md.block.insert_rule(md.block.list_rules,"r_block",before="list")
    kw=lambda c: dict(start_chars=list(c)) if s["sc"] else {}
    if "name" in s["ui"]: md.inline.register("r_name",r":(?P<u_name>\w+):|@(?=me)",u_inline2,before=s["uib"],**kw(":@"))
    if "nest" in s["ui"]: md.inline.register("r_nest",r"\{\{(?P<u_in>[\s\S]*?)\}\}",u_nest,before=s["uib"],**kw("{"))
    if "text" in s["ui"]: md.inline.register("r_text","§+",u_text,before=s["uib"],**kw(["§"]))
    for x in s["wb"]: md.block.register(x,None,wrap_b(x))
    for x in s["wi"]:
        if x in md.inline.rules: md.inline.register(x,None,wrap_i(x))
    for x in s["drop"]:
        if x in md.block.rules: md.block.rules.remove(x)
    for x in s["dropi"]:
        if x in md.inline.rules: md.inline.rules.remove(x)
    if s["shuf"]:
        q=random.Random(s["shuf"]); q.shuffle(md.block.rules); q.shuffle(md.inline.rules); q.shuffle(md.block.list_rules)
    if s["hook"]:
        def bp(md,st): st.env["seen"]=len(st.src)
        def br(md,st):
            for t in st.tokens:
                if t["type"]=="heading": t["attrs"]["id"]="h\"x"
        md.before_parse_hooks.append(bp); md.before_render_hooks.insert(0,br); md.after_render_hooks.append(lambda md,r,st: r+(["end"] if isinstance(r,list) else "END"))
    if r is not None:
        def ru(rr,*a,**k): return "<U %r %r>"%([x if isinstance(x,str) else x["type"] for x in a if isinstance(x,(str,dict))],sorted(k.items()))
        r.register("u",ru); r.register("ui",ru)
    return md
def u_inline2(inline,m,state):
    if m.group("u_name") is None: state.append_token({"type":"text","raw":"<me>"}); return m.end()
    return u_inline(inline,m,state)
SKIP={"__blank_line_starts__","abbrs_re","__abbr_keys__"}
def clean(env): return {k:v for k,v in env.items() if k not in SKIP}
def go(ns,md,s,d):
    try:
        if s["entry"]=="call" and not s["env"]: return md(d)
        st=None
        if s["env"] or s["entry"]=="state":
            st=ns().BlockState()
            if s["env"]: st.env.update(ref_links={"A":{"url":"/pre","label":"a"},"FOO":{"url":"/f&","label":"foo","title":"t\"<"}},ref_footnotes={"1":"note *x*\n"},ref_abbrs={"b":"bee"},__file__=TMP+"/inc/main.md")
        r,st=md.parse(d,st)
        return r,st.tokens,clean(st.env),st.cursor,st.src
    except NotImplementedError as e: return "NI:"+str(e)
    except RecursionError: return RecursionError
    except Exception as e: return type(e).__name__, str(e)
if __name__=="__main__":
    os.makedirs(TMP+"/inc",exist_ok=True)
    open(TMP+"/inc/inc.md","w").write("# inc *x*\n\n.. include:: main.md\n\n[a]\n"); open(TMP+"/inc/inc.txt","w").write("t <b>\n"); open(TMP+"/inc/main.md","w").write("m")
    seed=int(sys.argv[1]); secs=float(sys.argv[2]); R=random.Random(seed); t=time.time(); n=bad=ni=er=0; nis={}
    while time.time()-t<secs and bad<int(sys.argv[3] if len(sys.argv)>3 else 5):
        s=spec(R); 
        a,b=make(O,s),make(B,s)
        for _ in range(40):
            d=gen(R,s); w,h=go(O,a,s,d),go(B,b,s,d); n+=1
            if isinstance(h,str) and h.startswith("NI:"): ni+=1; nis[h]=nis.get(h,0)+1; continue
            if isinstance(w,tuple) and isinstance(w[0],str) and isinstance(w[1],str) and isinstance(h,tuple) and isinstance(h[1],str): er+=1; continue
            if w!=h:
                bad+=1
                def bd(x):
                    try: return go(O,make(O,s),s,x)!=go(B,make(B,s),s,x)
                    except BaseException: return False
                ch=bd(d)
                while ch:
                    ch=False
                    for z in (32,16,8,4,2,1):
                        i=0
                        while i<len(d):
                            x=d[:i]+d[i+z:]
                            if bd(x): d=x; ch=True
                            else: i+=1
                base=spec(random.Random(0)); 
                for k,v in dict(ps=[],lv=20,hard=False,esc=True,rend="html",tiq=False,dirs=[],toc=False,ub=None,ubq=False,ui=[],wb=[],wi=[],drop=[],dropi=[],shuf=0,hook=False,env=False,ptext=False,entry="call").items():
                    o=s[k]; s[k]=v
                    if not bd(d): s[k]=o
                w,h=go(O,make(O,s),s,d),go(B,make(B,s),s,d)
                print("--",{k:v for k,v in s.items() if v},"\n",ascii(d),"\n W",ascii(w)[:700],"\n H",ascii(h)[:700]); break

    print("seed",seed,"cases",n,"bad",bad,"errors",er,"notimpl",ni,nis)
