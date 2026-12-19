from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import numpy as np
import pandas as pd
p=Path(__file__).resolve().parent
plt.rcParams.update({'font.family':'Noto Sans CJK JP','axes.spines.top':False,'axes.spines.right':False,'figure.dpi':150})
names={'spectral':'平衡谱初解','greedy':'贪心','best5':'五选一','kick':'扰动贪心','anneal':'模拟退火','KL':'KL','beam':'束搜索'}
fig,ax=plt.subplots(1,2,figsize=(11.4,4.4),layout='constrained')
for folder,col,name in [('city','#226d85','全市'),('manhattan','#bf7046','曼哈顿')]:
    r=pd.read_csv(p/folder/'runs.csv'); r=r[r['lambda']==.5]
    pilot=pd.read_csv(p/folder/'pilot.csv')
    gain=(r.query("method=='spectral'").train_J.iloc[0]-pilot.groupby('budget').train_J.median())*100
    ax[0].plot(gain.index,gain,'o-',lw=2,label=name,color=col)
ax[0].set_xscale('log',base=4)
ax[0].set_xticks([100,400,1600,6400],['100','400','1,600','6,400'])
ax[0].axvline(1600,color='#aaa',ls=':',zorder=0)
ax[0].set(xlabel='候选交换评分次数',ylabel='相对谱初解的训练改善（百分点）',title='按训练数据选择预算');ax[0].legend(frameon=False)
r=pd.read_csv(p/'city/runs.csv');r=r[r['lambda']==.5]
for i,(m,l) in enumerate(names.items()):
    v=r[r.method==m].test_J*100
    lo,mid,hi=v.quantile([.25,.5,.75])
    ax[1].plot([lo,hi],[i,i],lw=4,color='#92b4c1',solid_capstyle='round')
    ax[1].plot(mid,i,'o',color='#185569')
ax[1].set_yticks(range(7),names.values());ax[1].invert_yaxis()
ax[1].set(xlabel='测试目标（%），越低越好',title='全市 1,600 次评分下的中位数与四分位区间')
for a in ax:a.grid(axis='x',alpha=.15)
fig.savefig(p/'budget_and_results.png',dpi=180);plt.close(fig)
d=pd.read_csv(p/'city/days.csv')
fig,ax=plt.subplots(figsize=(9.3,4.2),layout='constrained')
for m,l,seed,c in [('spectral',.5,-1,'#656565'),('kick',0,0,'#b76439'),('kick',.5,0,'#216784')]:
    z=d[(d.method==m)&(d['lambda']==l)&(d.seed==seed)]
    name=names[m] if m=='spectral' else f'扰动贪心，λ={l:g}'
    ax.plot(z.day,z.ratio*100,'o-',ms=3,lw=1.6,label=name,color=c)
ax.axvspan(21.5,31.5,color='#e6f1f4',zorder=0)
ax.set(xlim=(.5,31.5),xlabel='2019 年 7 月，蓝色背景为留出日',ylabel='跨组行程占比（%）',title='同一套固定分组的逐日表现（全市，种子 0）')
ax.legend(frameon=False,ncol=3,fontsize=9);fig.savefig(p/'daily_fixed_groups.png',dpi=180);plt.close(fig)
