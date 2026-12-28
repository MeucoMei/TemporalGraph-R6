"""Post-registration theorem check. No study data. Joint allocations in two scoring systems."""
import itertools as it, random, json, math, collections
def joint(d,e,k):
    # compressed generating function, integer counts without replacement
    D={(0,0,0):1}
    for (i,j),n in collections.Counter(zip(d,e)).items():
        T=collections.Counter()
        for (h,x,y),a in D.items():
            for b in range(min(n,k-h)+1):
                T[h+b,x+b*i,y+b*j]+=a*math.comb(n,b)
        D=T
    return {(x,y):a for (h,x,y),a in D.items() if h==k}
def check():
    rnd=random.Random(13005);cases=worlds=strict=0
    for m in range(1,11):
        for _ in range(100):
            d=[rnd.randrange(3) for _ in range(m)]
            e=[rnd.randrange(3) for _ in range(m)]
            for k in range(m+1):
                r=joint(d,e,k)
                test=collections.Counter((sum(d[i] for i in S),sum(e[i] for i in S)) for S in it.combinations(range(m),k))
                assert r==test and sum(r.values())==math.comb(m,k)
                gap=lambda x,y:2/(2+x)-2/(2+y)
                lo=min(gap(*t) for t in r);hi=max(gap(*t) for t in r)
                a,b=zip(*r);rl=gap(max(a),min(b));rh=gap(min(a),max(b))
                assert rl<=lo<=hi<=rh
                strict+=int(rl<lo or hi<rh);cases+=1;worlds+=sum(r.values())
    print(json.dumps({'scope':'synthetic only, after registration','seed':13005,'cases':cases,'assignments':worlds,'strictly_tighter':strict,'status':'PASS'},indent=2))
if __name__=='__main__':check()
