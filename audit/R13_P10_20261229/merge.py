"""P6: protected merge, epsilon=1/10. No target, truth, labels or fitting.

Index order is the fixed secondary key, ascending. Higher primary score wins.
The four columns are expected RR, Hit@1, Hit@3, Hit@10, not scores to sort.
Every realized ranking uses one shared uniform for the entire query.
"""
from functools import lru_cache
import numpy as np

_BUDGET = 0.1
# A loss can strictly exceed 1/10 only at base ranks b=1,...,9.
_B = np.arange(1,10,dtype=np.int64)
_F = (10*_B)//(10-_B)  # last rank allowed deterministically
_T = ((10*_B-(10-_B)*_F)*(_F+1))/(10*_B)  # probability of moving one further

@lru_cache(maxsize=1)
def _tables(size):
    r=np.arange(1,size+1,dtype=np.int64)
    m=np.empty((size,4),dtype=np.float64)
    m[:,0]=1./r
    m[:,1]=r<=1
    m[:,2]=r<=3
    m[:,3]=r<=10
    r.setflags(write=False)
    m.setflags(write=False)
    return r,m

def _inverse(order,r):
    pos=np.empty(len(order),dtype=np.int64)
    pos[order]=r
    return pos

def _plan(s,v,bonus):
    s=np.asarray(s,dtype=np.float64)
    v=np.asarray(v,dtype=np.bool_)
    bonus=float(bonus)
    if (s.ndim!=1 or not len(s) or v.shape!=s.shape or not np.isfinite(s).all()
          or not (0<=bonus<np.inf)):
        raise ValueError("expected aligned nonempty finite 1-D data and nonnegative finite bonus")
    n=len(s)
    # Reuse only a power-of-two-sized rank lookup; no input or outcome cache.
    r,table=_tables(1<<(n-1).bit_length())
    r=r[:n]
    base=np.argsort(-s,kind='stable')
    if bonus==0 or not v.any() or v.all():
        full=base
    else:
        fs=s.copy()
        fs[v]+=bonus
        if not np.isfinite(fs).all():raise ValueError("nonfinite increased score")
        full=np.argsort(-fs,kind='stable')
        # Binary64 round-to-nearest addition is monotone. Only collisions
        # of rounded totals can change an exact comparison. Resolve those
        # with a TwoSum residual then the same stable input key. This also
        # preserves the marked queue when distinct values round together.
        rounded=fs[full]
        left=np.flatnonzero(rounded[:-1]==rounded[1:])
        if len(left):
            a=full[left]
            b=full[left+1]
            if np.any((v[a]!=v[b])|((s[a]!=s[b])&v[a])):
                total=fs[v]
                first=s[v]
                second=total-first
                err=np.zeros(n)
                err[v]=(first-(total-second))+(bonus-second)
                full=np.lexsort((-err,-fs))
    r1=_inverse(full,r)
    head=base[:9]
    active=np.flatnonzero(r1[head]>_F[:len(head)])
    # An active candidate must be unmarked, and its exact loss would
    # exceed 1/10 at the full endpoint. All remaining U keep full rank.
    return base,full,r1,r,table,active

def _insert(base,full,r1,active,places):
    if not len(active):return full
    chosen=base[active]
    keep=np.ones(len(base),dtype=bool)
    keep[r1[chosen]-1]=False
    out=np.empty_like(full)
    other=np.ones(len(base),dtype=bool)
    other[places-1]=False
    out[places-1]=chosen
    out[other]=full[keep]
    return out

def predict(s,v,bonus):
    """Return arrays in input order and aggregate diagnostics for one query."""
    base,full,r1,r,table,ix=_plan(s,v,bonus)
    n=len(base)
    r0=_inverse(base,r)
    b=table[r0-1]
    f=table[r1-1]
    loss=b[:,0]-f[:,0]
    maximum=max(0.,float(loss.max()))
    p=_BUDGET/maximum if len(ix) else 1.
    mix=b+p*(f-b) if len(ix) else f.copy()
    if len(ix):
        fixed=_F[ix]
        t=_T[ix]
        order=_insert(base,full,r1,ix,fixed)
        det=table[_inverse(order,r)-1]
        brm=det.copy()
        adjust=(table[fixed]-table[fixed-1])*t[:,None]
        brm[base[ix]]+=adjust
        # If several U precede the same fractional M, credits accumulate.
        marked=order[np.asarray(v,dtype=bool)[order]]
        j=fixed-(ix+1-np.cumsum(np.asarray(v,dtype=bool)[base[:9]])[ix])
        np.add.at(brm,marked[j],-adjust)
        # Include saturated rows outside the head as well.
        exact=loss.copy()
        exact[base[ix]]=1./(ix+1)-1./(fixed+(t>0))
        most=max(0.,float(exact.max()))
    else:
        det=f.copy()
        brm=f.copy()
        most=maximum
    diag=dict(max_full_loss=maximum,max_brm_loss=max(0.,float((b[:,0]-brm[:,0]).max())),
              max_det_loss=max(0.,float((b[:,0]-det[:,0]).max())),
              max_global_loss=max(0.,float((b[:,0]-mix[:,0]).max())),
              n_bound=float(len(ix)), n_fractional=float(np.count_nonzero(_T[ix])),
              p_global=float(p),p_top=float(_T[0] if full[0]!=base[0] else 0.),
              mean_full_loss=float(np.maximum(loss,0).mean()),max_draw_loss=most)
    return dict(base=b,full=f,det=det,globalmix=mix,brm=brm),diag

def draw(s,v,bonus,z):
    """Return a single realized order as zero-based input indices."""
    if not 0<=z<1:raise ValueError("one common z in [0,1) required")
    base,full,r1,_,_,ix=_plan(s,v,bonus)
    return _insert(base,full,r1,ix,_F[ix]+(_T[ix]>z))
