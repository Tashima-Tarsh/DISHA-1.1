"""Fit ordered C/VC preferences on anonymized locked-XI arrays. No rank inputs."""
from pathlib import Path
import json
import numpy as np


def counts(x):
    # Estimate C preferences by pick share, then VC conditional on captain band.
    share = np.bincount(x.ravel()) / len(x)
    band = np.minimum(9, (share[x]*10).astype(int))
    c, v = band[:,0], band[:,1]
    return (np.bincount(c, minlength=10), np.bincount(band.ravel(), minlength=10),
            np.bincount(10*c+v,minlength=100).reshape(10,10),
            np.bincount((10*c[:,None]+band[:,1:]).ravel(),minlength=100).reshape(10,10))


def fit(groups):
    c, n, v, m = [sum(part) for part in zip(*groups)]
    return (c+10)/(n+110), (v+10)/(m+100)


def score(x, model):
    share = np.bincount(x.ravel()) / len(x)
    band = np.minimum(9,(share[x]*10).astype(int))
    c,v = model
    a = c[band]
    b = v[band[:,0,None],band[:,1:]]
    return float(np.log(a.sum(1)/a[:,0]).mean()+np.log(b.sum(1)/b[:,0]).mean())


if __name__ == "__main__":
    import sys
    files = sorted(Path(sys.argv[1]).glob("*.npz"))
    groups = [counts(np.load(f)["x"]) for f in files]
    losses = [score(np.load(f)["x"],fit(groups[:i]+groups[i+1:])) for i,f in enumerate(files)]
    c, v = fit(groups)
    print(json.dumps(dict(matches=len(groups),entries=int(sum(g[0].sum() for g in groups)),
                          mean_heldout_loss=float(np.mean(losses)),uniform_loss=float(np.log(110)),
                          captain=c.tolist(),vice=v.tolist()),indent=2))
