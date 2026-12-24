# Copyright (c) 2026 Ankan Ghosh
# All rights reserved.

# The experiment, reanalysed from the raw files without seeing our result.
# Written by a separate AI agent. Only file paths were changed. Run from the repo root.
import os; os.makedirs('checks/tmp', exist_ok=True)
import pandas as pd, numpy as np
D='data/raw/'; S='checks/tmp/'
o=pd.read_csv(D+'orders.csv',dtype={'created_at':str})
z=o.created_at.str.endswith('Z')
o['ts']=pd.to_datetime(o.created_at.str.rstrip('Z').str.replace('T',' '))+pd.to_timedelta(np.where(z,330,0),unit='m')
cm={'bombay':'Mumbai','mumbai':'Mumbai','bengaluru':'Bengaluru','bangalore':'Bengaluru','blr':'Bengaluru','gurugram':'Gurugram','gurgaon':'Gurugram','hyderabad':'Hyderabad','hyd':'Hyderabad'}
o['city']=o.city.str.strip().str.lower().map(cm)
print('test',o.is_test.sum(),'T-id',o.order_id.str.startswith('T').sum())
o=o[~o.is_test]
cols=['customer_id','store_id','rider_id','city','ts','status','gmv','discount','delivery_fee','promo_code','promised_minutes','delivered_minutes']
v=o[o.order_id.duplicated(keep=False)].groupby('order_id')[cols].nunique(dropna=False).gt(1).sum();print('cols disagreeing in dups',v.to_dict())
n0=len(o); o=o.drop_duplicates('order_id'); print('dups removed',n0-len(o)); print(o.status.value_counts().to_dict())
# different-id near dups
d=o[o.status=='DELIVERED'].sort_values(['customer_id','ts']); g=d.groupby('customer_id'); d['gap']=g.ts.diff().dt.total_seconds(); d['sg']=(d.gmv==g.gmv.shift())&(d.store_id==g.store_id.shift())
print('diff-id same gmv+store',d.sg.sum(), 'gaps<10min',(d.gap<600).sum(),'gaps 10-20',((d.gap>=600)&(d.gap<1200)).sum(),'20-30',((d.gap>=1200)&(d.gap<1800)).sum())
r=o[o.status=='REFUNDED'].copy(); r['base']=r.order_id.str[:-2]
j=r.merge(o[['order_id','ts','gmv','status','discount','delivery_fee']],left_on='base',right_on='order_id',suffixes=('','_o'))
print('ref join',len(r),len(j),j.status_o.value_counts().to_dict());print('refund ratio',(-j.gmv/j.gmv_o).describe().to_dict());print('delay h',((j.ts-j.ts_o).dt.total_seconds()/3600).describe().to_dict())
o=o[o.status!='REFUNDED'].merge(r[['base','gmv']].rename(columns={'base':'order_id','gmv':'refund'}),on='order_id',how='left'); o['refund']=o.refund.fillna(0)
L=pd.Timestamp('2026-09-28'); o['h']=o.ts.dt.hour; o['night']=o.h<4; o['post']=o.ts>=L; o['week']=(o.ts-pd.Timestamp('2026-08-03')).dt.days//7+1
g=pd.read_csv(D+'experiment_assignment.csv'); o=o.merge(g[['customer_id','experiment_group']],on='customer_id',how='left').rename(columns={'experiment_group':'grp'})
rc=pd.read_csv(D+'cost_rider_by_hour.csv').set_index('hour').rider_cost_per_order; o['rider']=o.h.map(rc)
o['netrev']=.22*(o.gmv-o.discount)+o.delivery_fee; o['m']=o.netrev-o.rider-7; o['mr']=o.m+.22*o.refund
o.to_pickle(S+'all.pkl'); d=o[o.status=='DELIVERED']; d.to_pickle(S+'d.pkl')
print('delivered',len(d)); print(d.groupby(['post','night']).size()); print(o.groupby(['post','night','grp']).status.value_counts(normalize=True).unstack())
print(d.groupby(['post','night','grp']).delivery_fee.value_counts().unstack()); print(d.groupby(['post','night','grp']).promo_code.value_counts(dropna=False,normalize=True).unstack())
print(d.groupby(['post','night','grp'])[['gmv','discount','delivery_fee','netrev','m','mr','refund','promised_minutes','delivered_minutes']].mean().round(3).to_string())
print(d.week.value_counts().sort_index().to_dict())
s=pd.read_csv(D+'stores.csv').set_index('store_id').night_enabled
print('night orders by night_enabled',d[d.night&d.post].store_id.map(s).value_counts().to_dict())
c=pd.read_csv(D+'customers.csv');x=d.merge(c,on='customer_id',suffixes=('','_c'));print('city mismatch',(x.city!=x.city_c).sum(),'order before signup',(x.ts<pd.to_datetime(x.signup_date)).sum())
print('test rows custs unassigned remaining',o.grp.isna().sum()); print('night by hour prelaunch',d[~d.post].groupby('h').size().head(6).to_dict())
import pandas as pd, numpy as np, scipy.stats as st, statsmodels.api as sm, statsmodels.formula.api as smf
from statsmodels.stats.multitest import multipletests
D='data/raw/'; S='checks/tmp/'
d=pd.read_pickle(S+'d.pkl'); a=pd.read_pickle(S+'all.pkl')
u=pd.read_csv(D+'experiment_assignment.csv').merge(pd.read_csv(D+'customers.csv'),on='customer_id').set_index('customer_id'); u['T']=(u.experiment_group=='free_delivery').astype(int)
u['ten']=(pd.Timestamp('2026-09-28')-pd.to_datetime(u.signup_date)).dt.days
P,Q=d[~d.post],d[d.post]; N=Q[Q.night]; Y=Q[~Q.night]
def add(n,s): u[n]=s.reindex(u.index).fillna(0)
add('pre_o',P.groupby('customer_id').size());add('pre_g',P.groupby('customer_id').gmv.sum());add('n',N.groupby('customer_id').size());add('ng',N.groupby('customer_id').gmv.sum());add('nm',N.groupby('customer_id').m.sum());add('nmr',N.groupby('customer_id').mr.sum())
add('day',Y.groupby('customer_id').size());add('dm',Y.groupby('customer_id').m.sum());add('dmr',Y.groupby('customer_id').mr.sum());add('dg',Y.groupby('customer_id').gmv.sum())
u['conv']=(u.n>0)*1.;u['rep']=(u.n>1)*1.;u['tm']=u.nm+u.dm;u['tmr']=u.nmr+u.dmr;u['tot']=u.n+u.day;u['pre_act']=(u.pre_o>0)*1.
add('nplaced',a[a.post&a.night].groupby('customer_id').size()); add('eve',Y[Y.h>=20].groupby('customer_id').size()); add('morn',Y[Y.h.between(4,9)].groupby('customer_id').size()); add('mid',Y[Y.h.between(10,19)].groupby('customer_id').size())
A,B=u[u['T']==1],u[u['T']==0]; nA,nB=len(A),len(B)
def diff(c,A=A,B=B,pr=True):
    x,y=A[c],B[c]; dd=x.mean()-y.mean(); va,vb=x.var()/len(x),y.var()/len(y); se=(va+vb)**.5; p=2*st.norm.sf(abs(dd/se)); r=x.mean()/y.mean(); sl=(va/x.mean()**2+vb/y.mean()**2)**.5
    if pr: print(f"{c:8s} T={x.mean():.5f} C={y.mean():.5f} d={dd:+.5f} [{dd-1.96*se:+.5f},{dd+1.96*se:+.5f}] rel={100*(r-1):+.2f}% [{100*(r*np.exp(-1.96*sl)-1):+.2f},{100*(r*np.exp(1.96*sl)-1):+.2f}] p={p:.3g}")
    return dd,se,p
def ratio(num,den,lab,A=A,B=B):
    o=[]
    for G in(A,B):
        G=G[G[den]>0]; r=G[num].sum()/G[den].sum(); e=G[num]-r*G[den]; o.append((r,(e**2).sum()**.5/G[den].sum()))
    dd=o[0][0]-o[1][0]; se=(o[0][1]**2+o[1][1]**2)**.5; p=2*st.norm.sf(abs(dd/se)); print(f"{lab:22s} T={o[0][0]:.4f} C={o[1][0]:.4f} d={dd:+.4f} [{dd-1.96*se:+.4f},{dd+1.96*se:+.4f}] rel={100*(o[0][0]/o[1][0]-1):+.2f}% p={p:.3g}"); return dd,se,p
print('SRM',nA,nB,'p',st.chisquare([nA,nB]).pvalue); ct=pd.crosstab(u.city,u['T']);print(ct,'city p',st.chi2_contingency(ct)[1])
u['ten_b']=pd.qcut(u.ten,5);print('tenure bin SRM p',st.chi2_contingency(pd.crosstab(u.ten_b,u['T']))[1])
print('--balance');[diff(c) for c in['pre_o','pre_g','ten','pre_act']]
f=smf.ols('T~pre_o+pre_g+ten+C(city)',u).fit(cov_type='HC1');print('joint balance F p',float(f.f_pvalue))
print('--effects'); ps={}
for c in['n','conv','rep','nplaced','ng','nm','nmr','day','dg','dm','tm','tmr','tot','eve','morn','mid']: ps[c]=diff(c)[2]
AC,BC=A[A.n>0],B[B.n>0];print('converters',len(AC),len(BC));ps['opc']=diff('n',AC,BC)[2];ps['aov']=ratio('ng','n','AOV')[2];ps['mpo']=ratio('nm','n','margin/order')[2];ratio('nmr','n','margin/order net ref')
ks=['n','conv','opc','aov','mpo','nm','day','tm'];r=multipletests([ps[k] for k in ks],method='holm');print('Holm',dict(zip(ks,r[1].round(5))))
print('Mann-Whitney n p',st.mannwhitneyu(A.n,B.n).pvalue)
print('dist n',pd.crosstab(u.n.clip(upper=8),u['T'],normalize='columns').round(4).to_string()); print('var/mean',A.n.var()/A.n.mean(),B.n.var()/B.n.mean(),'top1% share',A.n.nlargest(211).sum()/A.n.sum(),B.n.nlargest(209).sum()/B.n.sum())
rng=np.random.default_rng(1);v=u.n.values;t=u['T'].values.astype(bool);obs=v[t].mean()-v[~t].mean();pp=[(lambda q:v[q].mean()-v[~q].mean())(rng.permutation(t)) for _ in range(5000)];print('perm p n',(np.sum(np.abs(pp)>=abs(obs))+1)/5001)
print('--covariate adjusted')
for c in['n','conv','nm','day','tm']:
    f=smf.ols(f'{c}~T+pre_o+pre_g+ten+C(city)',u).fit(cov_type='HC1');print(c,round(f.params['T'],4),f.conf_int().loc['T'].round(4).tolist(),'p',f.pvalues['T'])
print('--weekly')
W=N.groupby(['customer_id','week']).size().unstack(fill_value=0).reindex(u.index).fillna(0); WT,WC=W[t],W[~t]
rows=[]
for w in W: 
    x,y=WT[w],WC[w];r=x.mean()/y.mean();s=(x.var()/nA/x.mean()**2+y.var()/nB/y.mean()**2)**.5;rows.append((w,int(x.sum()),int(y.sum()),x.mean(),y.mean(),100*(r-1),100*(r*np.exp(-1.96*s)-1),100*(r*np.exp(1.96*s)-1),2*st.norm.sf(abs(np.log(r)/s))))
R=pd.DataFrame(rows,columns='wk oT oC mT mC lift lo hi p'.split());R['holm']=multipletests(R.p,method='holm')[1];print(R.round(4).to_string())
# joint log-ratio covariance
IT=WT.values/WT.values.mean(0)-1;IC=WC.values/WC.values.mean(0)-1;V=np.cov(IT.T)/nA+np.cov(IC.T)/nB;L=np.log(WT.values.mean(0)/WC.values.mean(0));k=np.arange(8)
c=(k-3.5)/((k-3.5)**2).sum();b=c@L;s=(c@V@c)**.5;print(f'log-lift slope OLS {b:.4f} [{b-1.96*s:.4f},{b+1.96*s:.4f}] z={b/s:.2f} p2={2*st.norm.sf(abs(b/s)):.3g} -> {100*(np.exp(b)-1):.2f}%/wk')
Vi=np.linalg.inv(V);one=np.ones(8);m0=(one@Vi@L)/(one@Vi@one);q=(L-m0)@Vi@(L-m0);print('homogeneity Wald7',q,st.chi2.sf(q,7),'pooled lift',np.exp(m0)-1)
X=np.c_[one,k-3.5];be=np.linalg.solve(X.T@Vi@X,X.T@Vi@L);res=L-X@be;q2=res@Vi@res;print('GLS slope',be,np.sqrt(np.linalg.inv(X.T@Vi@X)[1,1]),'lack of fit p',st.chi2.sf(q2,6),'fitted lifts',(np.exp(X@be)-1).round(4))
for nm,cc in{'first4-last4':np.r_[np.ones(4)/4,-np.ones(4)/4],'wk9-10 vs 15-16':np.array([.5,.5,0,0,0,0,-.5,-.5]),'wk9 vs rest':np.r_[1,-np.ones(7)/7],'slope w10-16':np.r_[0,(np.arange(7)-3)/28],'slope w11-16':np.r_[0,0,(np.arange(6)-2.5)/17.5]}.items():
    e=cc@L;s=(cc@V@cc)**.5;print(nm,round(e,4),[round(e-1.96*s,4),round(e+1.96*s,4)],'p',2*st.norm.sf(abs(e/s)))
u['sl']=W.values@c;diff('sl',u[t],u[~t]);obs=(WT.values.mean(0)-WC.values.mean(0))@c;sv=u.sl.values;pp=[(lambda q:sv[q].mean()-sv[~q].mean())(rng.permutation(t)) for _ in range(5000)];print('perm slope p (abs scale)',(np.sum(np.abs(pp)>=abs(obs))+1)/5001)
ws=W.reset_index().melt('customer_id',value_name='y',var_name='week');ws['week']=ws.week.astype(float);ws['T']=ws.customer_id.map(u['T']);ws['id']=ws.customer_id.astype('category').cat.codes;ws['tw']=ws['T']*(ws.week-12.5)
f=smf.glm('y~T+C(week)+tw',ws,family=sm.families.Poisson()).fit(cov_type='cluster',cov_kwds={'groups':ws.id});print('Poisson cluster T:week',f.params['tw'],f.conf_int().loc['tw'].tolist(),f.pvalues['tw'],'T at mid',np.exp(f.params['T'])-1)
for G,nm in((WT,'T'),(WC,'C')): print('own trend',nm,np.polyfit(k,np.log(G.values.mean(0)),1)[0])
for nm,cc in(('w9-12',range(4)),('w13-16',range(4,8)),('w15-16',(6,7))):
    u['tmp']=W.values[:,list(cc)].sum(1);print(nm);diff('tmp',u[t],u[~t])
print('--cum conversion');fw=N.groupby('customer_id').week.min().reindex(u.index)
for w in range(9,17):
    x,y=(fw[t]<=w).mean(),(fw[~t]<=w).mean();se=(x*(1-x)/nA+y*(1-y)/nB)**.5;nx,ny=(fw[t]==w).sum(),(fw[~t]==w).sum();cu=W.loc[:,[q for q in W if q<=w]].sum(1);g=cu[t].mean()-cu[~t].mean();zz=g/(cu[t].var()/nA+cu[~t].var()/nB)**.5
    print(w,f'{100*x:.2f} {100*y:.2f} diff {100*(x-y):.2f} [{100*(x-y-1.96*se):.2f},{100*(x-y+1.96*se):.2f}] p={2*st.norm.sf(abs((x-y)/se)):.3g} new {nx} {ny} cumlift {100*(cu[t].mean()/cu[~t].mean()-1):.2f} z={zz:.2f}')
print('--breakeven')
mc,mt=B.nm.sum()/B.n.sum(),A.nm.sum()/A.n.sum();lift=A.n.mean()/B.n.mean()-1;print('mc,mt',mc,mt,'BE lift',mc/mt-1,'same basket',mc/(mc-25)-1,'obs',lift,'max affordable waiver/order',mc*lift/(1+lift),'fee ->',25-mc*lift/(1+lift))
mr,mtr=B.nmr.sum()/B.n.sum(),A.nmr.sum()/A.n.sum();print('net refunds BE',mr/mtr-1); print('loss total',(A.nm.mean()-B.nm.mean())*nA,'fee waived',25*A.n.sum(),'incremental orders',(A.n.mean()-B.n.mean())*nA,'waiver per incremental order',25*A.n.mean()/(A.n.mean()-B.n.mean()),'day orders needed/user',(B.nm.mean()-A.nm.mean())/(Y.m.mean()),'share base day',(B.nm.mean()-A.nm.mean())/B.dm.mean())
bs=[]
an,am,bn,bm=A.n.values,A.nm.values,B.n.values,B.nm.values
for _ in range(2000):
    i=rng.integers(0,nA,nA);j=rng.integers(0,nB,nB);be_=(bm[j].sum()/bn[j].sum())/(am[i].sum()/an[i].sum())-1;l=an[i].mean()/bn[j].mean()-1;q=bm[j].sum()/bn[j].sum();bs.append((be_,l,l-be_,q*l/(1+l)))
print('boot BE,lift,gap,maxwaiver 95%',np.percentile(bs,[2.5,97.5],axis=0).round(4).tolist())
print('MDE80 rel n',2.8*(A.n.var()/nA+B.n.var()/nB)**.5/B.n.mean(),'day',2.8*(A.day.var()/nA+B.day.var()/nB)**.5/B.day.mean(),'tm INR',2.8*(A.tm.var()/nA+B.tm.var()/nB)**.5)
u.to_pickle(S+'u.pkl');W.to_pickle(S+'W.pkl')
