# Copyright (c) 2026 Ankan Ghosh
# All rights reserved.

# The 12 answers, recomputed from the raw files in pandas, without seeing the SQL.
# Written by a separate AI agent. Only file paths were changed. Run from the repo root.
import pandas as pd, numpy as np
pd.set_option('display.width',220,'display.max_columns',50,'display.max_rows',300)
D='data/raw/'
raw=pd.read_csv(D+'orders.csv',keep_default_na=False,na_values={'delivered_minutes':['']})
cust=pd.read_csv(D+'customers.csv');stores=pd.read_csv(D+'stores.csv');exp=pd.read_csv(D+'experiment_assignment.csv')
rc=pd.read_csv(D+'cost_rider_by_hour.csv').set_index('hour').rider_cost_per_order
M={'bengaluru':'Bengaluru','bangalore':'Bengaluru','blr':'Bengaluru','mumbai':'Mumbai','bombay':'Mumbai','gurugram':'Gurugram','gurgaon':'Gurugram','hyderabad':'Hyderabad','hyd':'Hyderabad'}
o=raw.copy(); o['city_c']=o.city.str.strip().str.lower().map(M)
z=o.created_at.str.endswith('Z')
o['ist']=pd.to_datetime(o.created_at.str.replace('T',' ').str.rstrip('Z'))+pd.to_timedelta(z.astype(int)*330,unit='min')
o['isR']=o.status.eq('REFUNDED'); o['base']=o.order_id.str.replace(r'-R$','',regex=True)
L=pd.Timestamp('2026-09-28')
o['h']=o.ist.dt.hour; o['night']=o.h<4; o['since']=o.ist>=L; o['date']=o.ist.dt.normalize()
dd=o.drop_duplicates('order_id')
real=dd[~dd.is_test]
D_=real[real.status.eq('DELIVERED')].copy(); R=real[real.isR].copy()
from scipy import stats
S=D_[D_.since].copy(); G=lambda x:x.groupby(np.where(x.night,'night','day'))
R['pn']=R.base.map(dd.set_index('order_id').night);R['ps']=R.base.map(dd.set_index('order_id').since)
print('Q1',len(D_)); print(' test unique kept',len(D_)+870,' raw delivered no dedupe excl test',((raw.status=='DELIVERED')&~raw.is_test).sum(),'raw delivered',(raw.status=='DELIVERED').sum(),'byte-identical dedupe only',(raw.drop_duplicates().pipe(lambda x:(x.status.eq('DELIVERED')&~x.is_test).sum())),'excluding refunded parents',(~D_.order_id.isin(R.base)).sum(),'fully refunded',np.isclose(-R.gmv,R.base.map(dd.set_index('order_id').gmv)).sum())
gm=S.groupby('city_c').gmv.sum(); rf=R[R.ps].groupby('city_c').gmv.sum(); rfe=R[R.since].groupby('city_c').gmv.sum()
di=S.groupby('city_c').discount.sum()
print('Q2');t=pd.DataFrame({'gmv':gm,'ref_parent':rf,'net_parent':gm+rf,'ref_refundts':rfe,'net_refundts':gm+rfe,'net_also_disc':gm+rf-di});t.loc['TOTAL']=t.sum();print(t.sort_values('net_parent',ascending=False).round(2).to_string())
print('Q3',S.night.sum(),len(S),100*S.night.mean())
st=raw.assign(r=pd.to_datetime(raw.created_at.str.replace('T',' ').str.rstrip('Z')));st=st.loc[D_.index];sr=st[st.r>=L];print(' if raw stamps, no tz fix',(sr.r.dt.hour<4).sum(),len(sr),100*(sr.r.dt.hour<4).mean(), 'all16wk',100*D_.night.mean())
c=real[real.since&~real.isR];print(' incl cancelled',100*c.night.mean(), 'cancel rate',c.groupby('night').status.apply(lambda s:(s=='CANCELLED').mean()*100).to_dict())
S['ot']=S.delivered_minutes<=S.promised_minutes;S['ot2']=S.delivered_minutes<S.promised_minutes;S['ot10']=S.delivered_minutes<=10
S['netg']=S.gmv-S.discount
rmap=-R.set_index('base').gmv; S['ref']=S.order_id.map(rmap).fillna(0)
print('Q4/5');print(G(S)[['gmv','netg','ot','ot2','ot10','ref','delivered_minutes']].mean().round(6).to_string());print('AOV net refunds',G(S).apply(lambda x:(x.gmv-x.ref).mean()).to_dict())
S['rider']=S.h.map(rc); S['rev']=.22*S.netg+S.delivery_fee; S['cm0']=S.rev-S.rider-7
en=stores[stores.night_enabled]; nights=pd.date_range(L,S.date.max()); SN=len(en)*len(nights)
act=S[S.night].groupby(['store_id','date']).size(); print('Q6 storenights',SN,'active',len(act),'zero',SN-len(act),'orders per',act.describe().to_dict())
f=2300*SN
x=G(S)[['netg','gmv','discount','delivery_fee','rev','rider','cm0']].agg(['sum','mean']);print(x.T.to_string());n=S.night.sum()
print(' night CM',(S[S.night].cm0.sum()-f)/n,'total',S[S.night].cm0.sum()-f,'day CM',S[~S.night].cm0.mean(),'store cost/order',f/n,'only active',(S[S.night].cm0.sum()-2300*len(act))/n)
S['alt_refm']=S.cm0-.22*S.ref; S['alt_reff']=S.cm0-S.ref
for a in ['alt_refm','alt_reff']: print(a,'night',(S[S.night][a].sum()-f)/n,'day',S[~S.night][a].mean())
S['alt_gross']=S.netg+S.delivery_fee-S.rider-7;S['alt_disc']=.22*S.gmv-S.discount+S.delivery_fee-S.rider-7
for a in ['alt_gross','alt_disc']: print(a,'night',(S[S.night][a].sum()-f)/n,'day',S[~S.night][a].mean())
N=S[S.night]; nc=N.groupby('city_c').agg(n=('gmv','size'),cm0=('cm0','sum'),rm=('alt_refm','sum'),rf=('alt_reff','sum'),ds=('alt_disc','sum'));k=en.groupby('city').size()*len(nights)*2300
ac=act.reset_index().merge(stores).groupby('city').size()*2300
print('Q7');print(pd.DataFrame({'n':nc.n,'cm_total':nc.cm0-k,'CM':(nc.cm0-k)/nc.n,'active':(nc.cm0-ac)/nc.n,'storecost_per':k/nc.n,'before_store':nc.cm0/nc.n,'refund22':(nc.rm-k)/nc.n,'reffull':(nc.rf-k)/nc.n,'discfull':(nc.ds-k)/nc.n}).round(4).to_string())
v=N.groupby('customer_id').size();print('Q8',len(v),(v>=2).sum(),100*(v>=2).mean());vd=N.groupby('customer_id').date.nunique();print(' distinct nights',(vd>=2).sum(),100*(vd>=2).mean())
vg=v.to_frame('n').join(exp.set_index('customer_id'));print(vg.groupby('experiment_group').n.agg(lambda s:100*(s>=2).mean()).to_dict())
fg=N.sort_values('ist').drop_duplicates('customer_id');a=(fg.ist<=pd.Timestamp('2026-11-23')-pd.Timedelta(days=28));print(' mature 28d first cohort',100*v.loc[fg[a].customer_id].ge(2).mean())
print('Q9 parent');T=S.groupby('night')[['ref','gmv']].sum();T.loc['all']=T.sum();T['pct']=100*T.ref/T.gmv;print(T);Rs=R[R.since];
for b in [True,False]: num=-Rs[Rs.night==b].gmv.sum();print(' by refund ts night',b,num,100*num/T.loc[b,'gmv'])
print(' count rate',(S.ref>0).groupby(S.night).mean().mul(100).to_dict(),'on net gmv',(100*S.groupby('night').ref.sum()/S.groupby('night').netg.sum()).to_dict())
rr=o[o.isR].copy();pp=dd.set_index('order_id');rr['pn']=rr.base.map(pp.night);rr=rr[rr.base.map(pp.since).astype(bool)]
q=-rr.groupby('pn').gmv.sum();print(' without refund dedupe',q.to_dict(),100*q[True]/T.gmv[True],100*q[False]/T.gmv[False],'by city extra',(-rr.groupby('city_c').gmv.sum()).to_dict())
print('Q12');u=exp.merge(v.rename('n').reset_index(),how='left').fillna({'n':0})
def q12(u):
    g=u.groupby('experiment_group').n; m=g.mean();a=u[u.experiment_group=='free_delivery'].n;b=u[u.experiment_group=='control'].n
    w=stats.ttest_ind(a,b,equal_var=False);ci=w.confidence_interval();mt,mc=a.mean(),b.mean();se=np.sqrt(a.var()/len(a)/mt**2+b.var()/len(b)/mc**2)
    print(g.agg(['size','sum','mean']).to_string(),'lift',100*(mt/mc-1),'diff',mt-mc,'p',w.pvalue,'ci',tuple(ci),'rel ci',100*(mt/mc*np.exp(-1.96*se)-1),100*(mt/mc*np.exp(1.96*se)-1))
q12(u); print('SRM p',stats.chisquare(exp.experiment_group.value_counts()).pvalue)
print('any night');q12(u.assign(n=(u.n>0).astype(int)));print('orderers only');q12(u[u.n>0])
print('incl cancelled');vc=c[c.night].groupby('customer_id').size();q12(exp.assign(n=exp.customer_id.map(vc).fillna(0)))
print('day orders since');q12(exp.assign(n=exp.customer_id.map(S[~S.night].groupby('customer_id').size()).fillna(0)))
print('pre orders');q12(exp.assign(n=exp.customer_id.map(D_[~D_.since].groupby('customer_id').size()).fillna(0)))
N2=N.assign(g=N.customer_id.map(exp.set_index('customer_id').experiment_group));print(N2.groupby('g')[['gmv','netg','delivery_fee','rev','cm0','ref']].mean())
print('Q10',len(raw)-raw.order_id.nunique(),'byte',raw.duplicated().sum(),'nontest',(o.duplicated('order_id')&~o.is_test).sum(),'delivered nontest',(o.duplicated('order_id')&~o.is_test&o.status.eq('DELIVERED')).sum(),'rows in groups',o.duplicated('order_id',keep=False).sum())
print('Q11',z.sum(),z[raw.drop_duplicates('order_id').index].sum(),'if UTC kept: naive delivered since')
# keep order effect on UTC count
print('utc after dedupe & test, delivered',(z[D_.index]).sum())
wk=((S.date-L).dt.days//7);print(S.groupby(wk).night.agg(['sum','mean']).T.to_string())


# refund dup breakdown, raw-stamp versions of night metrics, UTC-stamp impact
z2=z.loc[D_.index]; true_n=D_.night; r=st.r; rn=r.dt.hour<4
print('delivered clean UTC rows flipping night flag without fix, all wk',(rn!=true_n).sum(),'since flag flips',((r>=L)!=D_.since).sum())
print('byte-dedupe: remaining dup rows',(~raw.duplicated()).sum()-raw.order_id.nunique())
print('noncanon after dedupe/clean',(D_.city!=D_.city_c).sum(),'noncanonical share since',)
print('Q4 naive inclusive of test/dups night AOV',raw[(o.night&o.since&o.status.eq('DELIVERED'))].gmv.mean())
print('Q6 pre-launch day CM all16wk',((.22*(D_.gmv-D_.discount)+D_.delivery_fee-D_.h.map(rc)-7)[~D_.night]).mean())
print('store cost excluded; free vs control CM incl store', (N2.groupby('g').cm0.mean()-f/n).to_dict())
fc=S[~S.night].store_id.isin(en.store_id).mean();print('day share enabled stores',fc)
