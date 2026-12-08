import sys,re,json
sys.path.insert(0,'scripts');sys.path.insert(0,'validator')
import discover_facts as df, research_verify as rv
from strict_evidence import proposition_tokens
def lcs(a,b):
    n,m=len(a),len(b);d=[[0]*(m+1) for _ in range(n+1)]
    for i in range(n):
        for j in range(m): d[i+1][j+1]=d[i][j]+1 if a[i]==b[j] else max(d[i][j+1],d[i+1][j])
    out=[];i,j=n,m
    while i and j:
        if a[i-1]==b[j-1]: out.append(a[i-1]);i-=1;j-=1
        elif d[i-1][j]>=d[i][j-1]: i-=1
        else: j-=1
    return out[::-1]
def run(urls,pat,numpat):
    S=[]
    for u in urls:
        try:t=df.fetch(u)
        except Exception as e: print('fail',u[:70],repr(e)[:30]);continue
        for s in rv.sentences(t,lo=25,hi=330):
            if re.search(pat,s,re.I) and re.search(numpat,s,re.I):S.append((u.split('/')[2],s))
    print(len(S),'sentences')
    res=[]
    for i,(da,a) in enumerate(S):
        for db,b in S[i+1:]:
            if da==db: continue
            l=lcs(proposition_tokens(a),proposition_tokens(b))
            if len(l)>=6: res.append((len(l),da,db,' '.join(l),a,b))
    res.sort(key=lambda x:-x[0])
    for r in res[:8]: print(r[0],r[1],'|',r[2],'\n  LCS:',r[3],'\n  A:',r[4][:230],'\n  B:',r[5][:230])
if __name__=='__main__':
    T=json.loads(sys.argv[1]);run(T['urls'],T['pat'],T['num'])
