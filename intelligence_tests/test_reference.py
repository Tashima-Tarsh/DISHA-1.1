import numpy as np
import pytest
from gl_engine.intelligence import models as m
rng=np.random.default_rng(42)
X=np.arange(60,dtype=float).reshape(30,2)/60
y=2*X[:,0]+rng.normal(0,.1,30)

def test_m01(): assert m.m01([2,2],[1,2])['variance']==0
def test_m02(): assert m.m02([0,2],2).tolist()==[1,.5]
def test_m03(): assert np.linalg.eigvalsh(m.m03(X)).min()>=0
def test_m04(): assert m.m04([1,2,3],[.5],2)['cdf']==2/3
def test_m05(): assert m.m05([3,3],3,p=1,event=1)['crps']==0
def test_m06(): assert m.m06(2,4)['mean']==.5
def test_m07(): assert np.isclose(m.m07([2,3],[1,1]).sum(),1)
def test_m08():
    f=m.m08(X,np.arange(30)%3,np.arange(30)%4,np.arange(30)%5,3);assert np.allclose(f(X[:2],[99,99],[99,99]).sum(1),1)
@pytest.mark.parametrize('family',['poisson','negative_binomial'])
def test_m09(family):
    f=m.m09(X,np.arange(30)%4,np.ones(30),family);assert f(X[:2],[0,1])[0]==0
def test_m10(): assert np.all(np.diff(m.m10(X,np.arange(30)%2)(X)['survival'])<=0)
def test_m11(): assert np.isfinite(m.m11(X,y).predict(X)).all()
@pytest.mark.parametrize('backend',['xgboost','lightgbm','catboost'])
def test_m12(backend): assert np.isfinite(m.m12(X,y,backend).predict(X)).all()
def test_m13(): assert (np.diff(m.m13(X,y)(X),axis=1)>=0).all()
def test_m14(): assert (m.m14(X,y)(X)[1]>0).all()
@pytest.mark.parametrize('kind',['gru','transformer'])
def test_m15(kind):
    import torch
    f=m.m15(5,kind);f.eval();a=torch.tensor([[1,2,3,4]]);b=torch.tensor([[1,2,4,3]]);assert torch.allclose(f(a)[:,:2],f(b)[:,:2],atol=1e-6)
    loss=torch.nn.functional.cross_entropy(f(a[:,:-1]).reshape(-1,5),a[:,1:].reshape(-1));loss.backward();assert any(p.grad is not None for p in f.parameters())
def test_m16():
    import torch
    f=m.m16(2);out=f(torch.ones((3,2)),torch.eye(3));out.sum().backward();assert out.shape==(3,16)
def test_m17(): assert np.allclose(m.m17([[1,0],[0,1]],[1,3]),[.25,.75])
def test_m18():
    lo,hi=m.m18(np.ones(30),[3]);assert lo[0]==2 and hi[0]==4
def test_m19(): assert m.m19('ambiguous','confirmed',True)=='unknown'
def test_m20(): assert sorted(m.m20(np.zeros((11,11)),rng))==list(range(11))
def test_m21():
    for seed in range(50):
        s=m.m21([1,2,3,4,5],np.random.default_rng(seed));assert len(s)==20 and max(np.bincount(s))<=4 and all(a!=b for a,b in zip(s,s[1:]))
def test_m22(): assert np.isclose(m.m22([0,0],[[1,0],[0,1]]).sum(),1)
def test_m23(): assert m.m23([0,1],[True,False]).tolist()==[1,0]
def test_m24(): assert m.m24([0,1],[False,True]).tolist()==[0,1]
def test_m25():
    s={'runs':0,'legal':0,'wickets':0,'limit':120};s=m.m25(s,{'kind':'no_ball','runs':1});assert s['legal']==0 and s['free_hit'];
    with pytest.raises(ValueError):m.m25(s,{'kind':'wicket'})
    s=m.m25(s,{'kind':'legal','runs':4});assert s['legal']==1 and s['runs']==5
def test_m26():
    f=lambda r:r.normal(size=2);assert np.array_equal(m.m26(f,10)['samples'],m.m26(f,10)['samples'])
def test_m27(): assert m.m27([[0,1],[2,3]],np.eye(2),10).shape==(10,2)
def test_m28(): assert np.isclose(m.m28([1,2],[.5,.5],[.1,.9])['weights'].sum(),1)
def test_m29(): assert m.m29(rng.exponential(size=500),1)['status']=='EXTRAPOLATION_NOT_CALIBRATED'
def test_m30(): assert m.m30({'runs':50},{'version':'test','linear':{'runs':1},'highest_bonus':{'runs':[(25,4),(50,8)]}})==58
def test_m31():
    roster=[{'id':i,'eligible':True,'credit':8,'role':'BAT','team':str(i%2)} for i in range(3)];rules={'size':2,'budget':16,'roles':{'BAT':(2,2)},'team_max':1};assert not m.m31(roster,[0,1],0,1,rules);assert m.m31(roster,[0,2],0,2,rules)
def test_m32(): assert m.m32([[2,3,3]]).tolist()==[[3,1,1]]
def test_m33(): assert m.m33('practice_top_k',[1,2],[50,60],1)==.5
def test_m34():
    f=lambda _: {'verified':True,'value':1};assert len(m.m34({'a':([],f),'b':(['a'],f)}))==2
    with pytest.raises(ValueError):m.m34({'a':(['b'],f),'b':(['a'],f)})
def test_m35(): assert [len(i) for i in m.m35(['2025-01-01','2025-01-02','2025-01-03'],'2025-01-02','2025-01-03')]==[1,1,1]
def test_m36(): assert m.m36([1,2],[1,2],[-np.inf,1.5,np.inf])==0
