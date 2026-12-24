# Copyright (c) 2026 Ankan Ghosh
# All rights reserved.

# The business case, attacked by an agent told to act as a hostile finance reviewer.
# Written by a separate AI agent. Only file paths were changed. Run from the repo root.
import pandas as pd, numpy as np, json
from scipy import stats
D='data/raw/'
o=pd.read_csv(D+'orders.csv'); c=pd.read_csv(D+'customers.csv'); s=pd.read_csv(D+'stores.csv'); a=pd.read_csv(D+'experiment_assignment.csv'); rc=pd.read_csv(D+'cost_rider_by_hour.csv').set_index('hour').rider_cost_per_order
utc=o.created_at.str.endswith('Z')
ts=pd.to_datetime(o.created_at.str.replace('T',' ').str.replace('Z',''))
o['ts']=ts+pd.to_timedelta(np.where(utc,330,0),unit='m')
o=o.drop_duplicates('order_id')
o=o[~o.is_test.astype(str).eq('True')]
print('status',o.status.value_counts().to_dict(),'ts range',o.ts.min(),o.ts.max())
rf=o[o.status=='REFUNDED'].assign(k=lambda d:d.order_id.str[:-2]).set_index('k').gmv.mul(-1)
print('dup refunds',rf.index.duplicated().sum())
d=o[o.status=='DELIVERED'].copy()
d['city']=d.store_id.map(s.set_index('store_id').city)
d['refund']=d.order_id.map(rf).fillna(0)
d['g']=d.customer_id.map(a.set_index('customer_id').experiment_group); d['ccity']=d.customer_id.map(c.set_index('customer_id').city)
print('unassigned',d.g.isna().sum(),'city mismatch cust/store',(d.city!=d.ccity).sum(), 'signup max',c.signup_date.max())
L=pd.Timestamp('2026-09-28'); d['post']=d.ts>=L; d['night']=d.ts.dt.hour<4; d['date']=d.ts.dt.normalize()
print(d.groupby(['post','night']).size().to_dict())
d['pre_s']=.22*(d.gmv-d.discount)+d.delivery_fee-d.ts.dt.hour.map(rc)-7
d['strict']=d.pre_s-.78*d.discount-d.refund; d['fulldisc']=d.pre_s-.78*d.discount; d['ref22']=d.pre_s-.22*d.refund
N=d[d.post&d.night]; Y=d[d.post&~d.night]; P=d[~d.post]
en=s[s.night_enabled]; SC=2300*56*len(en)
print('claim1',(N.pre_s.sum()-SC)/len(N),Y.pre_s.mean(),len(N),len(Y)); print('strict day/night',Y.strict.mean(),(N.strict.sum()-SC)/len(N))
print('fee by group night',N.groupby('g').delivery_fee.describe()[['min','max']].to_dict())
a['city']=a.customer_id.map(c.set_index('customer_id').city)
nu=a.groupby(['city','experiment_group']).size().unstack(); print(nu)
u=a.set_index('customer_id')
u['no']=N.groupby('customer_id').size(); 
for k in ['pre_s','strict','fulldisc','ref22']: u[k]=N.groupby('customer_id')[k].sum()
u['day']=Y.groupby('customer_id').size(); u['pre']=P.groupby('customer_id').size(); u['daym']=Y.groupby('customer_id').pre_s.sum(); u['prem']=P.groupby('customer_id').pre_s.sum()
u=u.fillna(0); rng=np.random.default_rng(7)
C=u[u.experiment_group=='control']
tot={}
for city,g in C.groupby('city'):
    f=len(u[u.city==city])/len(g); O=g.no.sum()*f
    r={'orders/sn':O/224,'be':2300/(g.pre_s.sum()/g.no.sum()),'be_strict':2300/(g.strict.sum()/g.no.sum()),'be_disc':2300/(g.fulldisc.sum()/g.no.sum()),'be_ref22':2300/(g.ref22.sum()/g.no.sum())}
    for k in ['pre_s','ref22','fulldisc','strict']:
        r[k]=g[k].sum()*f-515200; tot.setdefault(k,{})[city]=r[k]
    b=np.array([g.pre_s.values[rng.integers(0,len(g),len(g))].sum() for _ in range(3000)])*f
    r['ci']=np.percentile(b-515200,[2.5,97.5]).round(); r['ppos']=(b>515200).mean()
    for n in (3,2,1): r[f'ret{n}']=r['pre_s']+515200 and 128800*n/(r['pre_s']+515200); 
    r['persn3']=O/168; r['persn2']=O/112
    print(city,{k:(np.round(v,3)) for k,v in r.items()})
for k,v in tot.items(): print(k,'all',round(sum(v.values())),'B+M',round(v['Bengaluru']+v['Mumbai']),'B',round(v['Bengaluru']))
t=u[u.experiment_group!='control']
mo=lambda g:g.pre_s.sum()/g.no.sum()
print('be lift',mo(C)/mo(t)-1,'lift',t.no.mean()/C.no.mean()-1)
b=[]
for _ in range(1000):
    x=t.iloc[rng.integers(0,len(t),len(t))]; y=C.iloc[rng.integers(0,len(C),len(C))]; b.append(mo(y)/mo(x)-1)
print('be lift ci',np.percentile(b,[2.5,97.5]))
print('day margin/user diff',t.daym.mean()-C.daym.mean(),stats.ttest_ind(t.daym,C.daym,equal_var=False).pvalue,'night',t.pre_s.mean()-C.pre_s.mean(),stats.ttest_ind(t.daym+t.pre_s,C.daym+C.pre_s,equal_var=False))
# DiD
nn=u.no>0; ch=u.day-u.pre
x,y=ch[nn],ch[~nn]; se=np.sqrt(x.var()/len(x)+y.var()/len(y)); print('DiD',x.mean()-y.mean(),x.mean()-y.mean()-1.96*se,x.mean()-y.mean()+1.96*se,len(x))
for cc in ['Bengaluru','Mumbai','Gurugram','Hyderabad']:
    m=u.city==cc; x,y=ch[nn&m],ch[~nn&m]; print(cc,'did',round(x.mean()-y.mean(),3),round(np.sqrt(x.var()/len(x)+y.var()/len(y))*1.96,3))
z=u[u.pre==0]; print('no pre orders',len(z),z[z.no>0].day.mean(),z[z.no==0].day.mean())
print('all users day pre/post',u.pre.mean(),u.day.mean(),'control only did',ch[nn&(u.experiment_group=="control")].mean()-ch[~nn&(u.experiment_group=="control")].mean())
gh=u[u.city.isin(['Gurugram','Hyderabad'])]; q=gh[gh.no>0]; loss=-(tot['pre_s']['Gurugram']+tot['pre_s']['Hyderabad'])
print('G/H fee loss',loss,'day margin of night custs',q.daym.sum(),'drop needed',loss/q.daym.sum(), 'n',len(q))
# store-level
en_d=N.groupby(['store_id']).agg(n=('pre_s','size'),m=('pre_s','sum'))
ctl=N[N.g=='control'].groupby('store_id').agg(n=('pre_s','size'),m=('pre_s','sum'))
f=nu.sum(axis=1)/nu.control
ctl['city']=ctl.index.map(s.set_index('store_id').city); ctl['persn']=ctl.n*ctl.city.map(f)/56; ctl['margin']=ctl.m*ctl.city.map(f)-128800; print(ctl.round(1))
# multi store use
for cc,g in N.groupby('city'):
    k=g.groupby('customer_id').store_id.agg(['size','nunique']); r=k[k['size']>=2]; r4=k[k['size']>=4]
    print(cc,'repeat night cust >1 store',(r['nunique']>1).mean(),'4+ orders mean stores',r4['nunique'].mean())
# day halo stores
e=d[~d.night].assign(en=lambda z:z.store_id.isin(en.store_id)).groupby(['en','post']).size(); print(e)
# basket
Nc=N[N.g=='control']; print('basket<182 share',(Nc.pre_s<0).mean(),'gmv q',Nc.gmv.quantile([.1,.25,.5,.75,.9]).tolist())
sn=N.groupby(['store_id','date']).size(); print('max sn',sn.max(),'nstorenights',len(sn))
#mins vs load
N2=N.join(sn.rename('load'),on=['store_id','date']); N2['late']=N2.delivered_minutes>N2.promised_minutes
print(N2.groupby(pd.cut(N2.load,[0,20,30,40,50,70])).agg(late=('late','mean'),m=('delivered_minutes','mean'),n=('late','size')))
# forecast
T=N.groupby('date').size(); print('var/mean total',T.var()/T.mean(), 'last14',T[-14:].mean(),T[-14:].var()/T[-14:].mean(),len(T))
print('exact poisson MAPE floor',np.mean([np.mean(np.abs(rng.poisson(m,2000)-m)/m) for m in [T[-28:].mean()]]))
res={}
for w in (4,5,6):
  tr,te=T[:7*w],T[7*w:]
  dw=lambda q:q.groupby(q.index.dayofweek).mean()
  pr={'mean7':tr[-7:].mean(),'mean14':tr[-14:].mean(),'mean21':tr[-21:].mean(),'mean28':tr[-28:].mean(),'dow14':te.index.dayofweek.map(dw(tr[-14:])).values,'dow28':te.index.dayofweek.map(dw(tr[-28:])).values}
  tt=np.arange(len(tr)); sl=np.polyfit(tt,np.log(tr.values),1); pr['loglin']=np.exp(np.polyval(sl,np.arange(len(tr),len(T))))
  for k,v in pr.items(): res.setdefault(k,[]).append((abs(v-te)/te).mean()*100)
print({k:(round(np.mean(v),2),np.round(v,2)) for k,v in res.items()})
wk=(N.date-L).dt.days//7+9
W=N.assign(w=wk).groupby(['w','g']).size().unstack(); print(W, W.free_delivery/len(t)/(W.control/len(C))-1)
lw=N[(N.date>='2026-10-26')&(N.g=='control')].groupby('city').pre_s.sum()*f-257600; print('last4wk control scaled margin per 4wk',lw)
# fee what-if
sl=(t.no.mean()/C.no.mean()-1)/25
for fee in (25,35,40,49):
  k=1-sl*(fee-25); print(fee,{cc:round((tot['pre_s'][cc]+515200+(fee-25)*C[C.city==cc].no.sum()*f[cc])*k-515200) for cc in f.index})
