# SPDX-License-Identifier: GPL-3.0-or-later
# mini-emulateur ARC600 (sous-ensemble) : execute les vrais octets apres les ecritures du kit
import re,subprocess,tempfile
TMP=tempfile.mkdtemp()
def charger(chemin):
    global d
    with open(chemin,"rb") as f:d=f.read()
d=b""  # rempli par charger()
M=0xffffffff;sg=lambda x:x-(1<<32) if x>>31 else x
class Cpu:
    def __init__(s):
        s.m=bytearray(0x600000)
        for o,n,b in((0x200,0x34bc00,0x40000),(0x34be00,0xc3e00,0x38c000),(0x40fe00,0x50200,0x4e6000)):s.m[b:b+n]=d[o:o+n]
        s.r=[0]*64;s.c={};s.w=set();s.hook={};s.n=0;s.Z=s.N=s.C=s.V=0
    def rd(s,a,n):assert a%n==0,hex(a);return int.from_bytes(s.m[a:a+n],'little')
    def wr(s,a,v,n):
        assert a%n==0,hex(a);s.m[a:a+n]=(v&(1<<8*n)-1).to_bytes(n,'little')
        for k in range(n):s.w.add(a+k)
    def dis(s,pc):
        if pc in s.c:return s.c[pc]
        open(TMP+'/e.bin','wb').write(s.m[pc:pc+256]);subprocess.run(['arc-linux-gnu-objcopy','-I','binary','-O','elf32-littlearc','-B','arc','--rename-section','.data=.text,code,alloc,load,readonly,contents',f'--change-section-address=.data={pc:#x}',TMP+'/e.bin',TMP+'/e.elf'],check=True);t=subprocess.run(['arc-linux-gnu-objdump','-d','-M','cpu=arc600',TMP+'/e.elf'],capture_output=True,text=True,check=True).stdout
        L=[]
        for l in t.splitlines():
            f=l.split('\t')
            if len(f)>=3 and re.match(r'\s*[0-9a-f]+:$',f[0]):
                a=int(f[0].strip(' :'),16);h=f[1].split();k=2*len(h)
                L.append((a,f[2].strip(),f[3] if len(f)>3 else '',f[4] if len(f)>4 else '',k))
        for i,(a,op,ar,cm,k) in enumerate(L[:-3]):s.c.setdefault(a,(op,ar.strip(),cm,k))
        return s.c[pc]
    def reg(s,x):
        N={'fp':27,'sp':28,'gp':26,'blink':31}
        return N[x] if x in N else int(x[1:])
    def val(s,x):return s.r[s.reg(x)] if re.match(r'(r\d+|fp|sp|gp|blink)$',x) else int(x,0)&M
    def cond(s,c):
        Z,N,C,V=s.Z,s.N,s.C,s.V
        return {'eq':Z,'ne':not Z,'c':C,'lo':C,'nc':not C,'hs':not C,'hi':not C and not Z,'ls':C or Z,'ge':N==V,'lt':N!=V,'gt':not Z and N==V,'le':Z or N!=V}[c]
    def step(s,pc):
        op,ar,cm,k=s.dis(pc)
        if op.startswith('.'):raise Exception((hex(pc),op,ar,cm,k))
        s.n+=1;nx=pc+k;base,*sf=op.replace('_s','').split('.')
        A=re.findall(r'\[[^\]]*\]|[^,\[\]]+',ar)
        tgt=None
        t=re.search(r';([0-9a-f]+)',cm)
        if t:tgt=int(t.group(1),16)
        delay='d' in sf and base in('b','bl','j','jl','beq','bne')
        def go(a):
            if delay:s.step(nx)
            return a
        def mem(x):
            p=x[1:-1].split(',')
            if p[0]=='pcl':return (pc&~3)+int(p[1],0),None
            b=s.val(p[0]);o=s.val(p[1]) if len(p)>1 else 0
            if 'as' in sf:o*={'ld':4,'ldh':2,'ldw':2,'ldb':1}[base]
            return (b+o)&M,(p[0],b+o)
        if base in('ld','ldh','ldw','ldb'):
            a,wb=mem(A[1]);n={'ld':4,'ldh':2,'ldw':2,'ldb':1}[base]
            if 'ab' in sf:a=s.val(A[1][1:-1].split(',')[0])
            v=s.rd(a,n)
            if 'x' in sf and v>>(8*n-1):v-=1<<8*n
            if 'aw' in sf or 'ab' in sf:s.r[s.reg(wb[0])]=wb[1]&M
            s.r[s.reg(A[0])]=v&M;return nx
        if base in('st','sth','stw','stb'):
            a,wb=mem(A[1])
            if 'aw' in sf:s.r[s.reg(wb[0])]=wb[1]&M
            s.wr(a,s.val(A[0]),{'st':4,'sth':2,'stw':2,'stb':1}[base]);return nx
        if base=='push':s.r[28]-=4;s.wr(s.r[28],s.val(A[0]),4);return nx
        if base=='pop':s.r[s.reg(A[0])]=s.rd(s.r[28],4);s.r[28]+=4;return nx
        if base=='nop':return nx
        if base=='bl':
            r=nx+(s.dis(nx)[3] if delay else 0);go(0);s.r[31]=r;return tgt
        if base=='b':return go(tgt)
        if base in('j','jl'):
            a=s.val(ar.strip('[]'))
            if base=='jl':s.r[31]=nx
            return go(a)
        if base[0]=='b' and base[1:] in('eq','ne','c','nc','lo','hs','hi','ls','ge','lt','gt','le'):return go(tgt) if s.cond(base[1:]) else nx
        if base in('cmp','btst'):
            a,b=s.val(A[0]),s.val(A[1])
            if base=='btst':x=a&(1<<(b&31));s.Z,s.N=x==0,x>>31
            else:x=(a-b)&M;s.Z=x==0;s.N=x>>31;s.C=int(a<b);s.V=int((sg(a)-sg(b))!=sg(x))
            return nx
        if sf and sf[-1] in('ne','eq') :
            if not s.cond(sf[-1]):return nx
        D=s.reg(A[0]);a=s.val(A[1]);b=s.val(A[2]) if len(A)>2 else None
        f={'mov':lambda:a,'add':lambda:a+(b or 0),'sub':lambda:a-b,'or':lambda:a|b,'and':lambda:a&b,'xor':lambda:a^b,'asl':lambda:a<<((1 if b is None else b)&31),'lsr':lambda:a>>((1 if b is None else b)&31),'asr':lambda:sg(a)>>((1 if b is None else b)&31),'add1':lambda:a+2*b,'add2':lambda:a+4*b,'add3':lambda:a+8*b,'bset':lambda:a|1<<b,'extb':lambda:a&255,'extw':lambda:a&65535,'sexw':lambda:(a&65535)-((a&32768)<<1)}
        x=f[base]()&M;s.r[D]=x
        if 'f' in sf:s.Z=x==0;s.N=x>>31
        return nx
    def run(s,pc,*a,regs={},lim=3000000):
        s.r=[0xdead0000+i for i in range(64)]
        for i,v in enumerate(a):s.r[i]=v&M
        for i,v in regs.items():s.r[i]=v
        s.r[28]=0x5ff000;s.r[31]=0xfffffffc&M;sav=s.r[13:28]+[s.r[28]];s.n=0
        while pc!=0xfffffffc:
            if pc in s.hook:
                r=s.hook[pc](s);pc=s.r[31] if r is None else r;continue
            assert s.n<lim,'boucle';pc=s.step(pc)
        s.sav=(sav,s.r[13:28]+[s.r[28]]);return s.r[0]
