"""Generate the research figures and named zone lookup. Use a Chinese font."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.ticker import PercentFormatter
import numpy as np
import pandas as pd
from shapely.geometry import shape
import shapefile

ink="#17344A"
muted="#4C6476"
ocean="#2057A0"
teal="#00776B"
rust="#BA5024"
light="#D2DFE4"
plt.rcParams.update({"font.family":"sans-serif","font.sans-serif":["Microsoft YaHei","Noto Sans CJK SC","DejaVu Sans"],
                     "axes.spines.top":False, "axes.spines.right":False, "axes.spines.left":False,
                     "axes.edgecolor":light,"xtick.color":muted,"ytick.color":muted,"text.color":ink,
                     "axes.labelcolor":ink,"axes.titlecolor":ink,"axes.titleweight":"bold","axes.titlepad":11,
                     "axes.titlelocation":"left","font.size":11,"axes.unicode_minus":False,
                     "legend.frameon":False,"xtick.major.size":0,"ytick.major.size":0})
territory=pd.read_csv("results/district_map.csv",index_col=0)
period=pd.read_csv("results/traffic.csv")
test=period[(period.period=="future")&(period.stage=="final")].set_index("rule")
daily=pd.read_csv("results/traffic_daily.csv")
methods=[4,12,17]
names=["跨区优先","全天均衡","分时均衡"]
palette=[muted,teal,rust]


def export(graph, filename):
    graph.savefig("figures/"+filename+".png",dpi=225,bbox_inches="tight",pad_inches=.08)
    plt.close(graph)


def get_maps():
    with shapefile.Reader("../../data/taxi_zones.zip") as reader:
        records={item.record.LocationID:(item.record.zone,shape(item.shape.__geo_interface__)) for item in reader.iterShapeRecords()}
    regions=territory[["4","12","17"]].copy()
    regions["17"]=regions["17"].map({1:4,2:2,3:3,4:1})
    regions.columns=["cut","daily","peak"]
    regions.insert(0,"name",[records[zone][0] for zone in regions.index])
    regions.to_csv("results/named_districts.csv",encoding="utf-8-sig")
    return regions,records


def maps():
    regions,records=get_maps()
    colors=["#117B70","#D68A18","#4168AA","#915793"]
    figure,axes=plt.subplots(1,3,figsize=(10.2,4.65),layout="constrained")
    for axis,method,title,field in zip(axes,methods,names,["cut","daily","peak"]):
        polys,fill=[],[]
        for zone in regions.index:
            region=records[zone][1]
            for part in getattr(region,"geoms",[region]):
                polys.append(np.asarray(part.exterior.coords))
                fill.append(colors[regions.at[zone,field]-1])
        axis.add_collection(PolyCollection(polys,facecolors=fill,edgecolors="white",linewidths=.64))
        axis.autoscale_view()
        axis.set_aspect("equal")
        axis.set_axis_off()
        axis.margins(.01)
        axis.set_title(title,loc="center",fontsize=15)
        axis.text(.5,-.038,f"跨区 {test.at[method,'cut']:.2%}   ·   全天越界 {int(test.at[method,'violations'])} 天",
                  ha="center",va="top",transform=axis.transAxes,fontsize=11,color=ink)
    export(figure,"maps")


def time_charts():
    figure,axes=plt.subplots(1,2,figsize=(10.4,3.1),layout="constrained",gridspec_kw={'width_ratios':[1.15,1]})
    axis=axes[0]
    for method,title,color in zip(methods,names,palette):
        records=daily[(daily.rule==method)&(daily.month>=13)]
        axis.plot(np.arange(1,61),records.morning*100,lw=1.9,color=color,label=title)
    axis.set_xticks([1,15,32,46,60],["1月1日","1月15日","2月1日","2月15日","2月29日"])
    axis.set_xlim(1,60)
    axis.set_ylim(0,21)
    axis.grid(axis="y",alpha=.2)
    axis.set_title("早高峰每日最严重的越界幅度（百分点）",fontsize=12)
    axis.legend(ncol=3,loc="lower center",bbox_to_anchor=(.5,-.28),fontsize=10,handlelength=1.5,columnspacing=1.1)
    axis=axes[1]
    places=np.arange(2)
    for offset,method,title,color in zip([-.23,0,.23],methods,names,palette):
        vals=[100*period[(period.rule==method)&(period.stage=='final')&(period.period==part)].excess.iloc[0] for part in ['next_weekday','next_weekend']]
        bars=axis.bar(places+offset,vals,width=.21,color=color,label=title)
        axis.bar_label(bars,fmt="%.2f",fontsize=10,padding=3)
    axis.set_xticks(places,["周一至周五（43 天）","周六、日（17 天）"])
    axis.set_ylim(0,8.7)
    axis.set_title("全天平均越界幅度（百分点）",fontsize=12)
    axis.legend(ncol=3,loc="lower center",bbox_to_anchor=(.5,-.28),fontsize=10,handlelength=1.4,columnspacing=1.1)
    export(figure,"daily")


def monthly():
    data=pd.read_csv("results/rolling.csv")
    figure,axes=plt.subplots(1,2,figsize=(10.4,3.1),layout="constrained")
    for axis,field,title in zip(axes,["cut","morning"],["次月跨区行程占比（%）","次月早高峰平均越界幅度（百分点）"]):
        for method,name,color in zip(methods,names,palette):
            sample=data[data.rule==method]
            axis.plot(sample.test,sample[field]*100,color=color,marker="o",label=name,lw=2)
        axis.set_xticks(range(8,13),[f"{month} 月" for month in range(8,13)])
        axis.set_title(title,fontsize=12)
        axis.grid(axis="y",alpha=.23)
        axis.legend(ncol=3,loc="lower center",bbox_to_anchor=(.5,-.3),fontsize=10)
    export(figure,"rolling")


def circles():
    data=pd.read_csv("results/social_summary.csv")
    figure,axes=plt.subplots(1,2,figsize=(10.3,3.65),layout="constrained",gridspec_kw={'width_ratios':[1.2,1]})
    labels=["首日接触","三日有无","三日时长","时长对数","自报友谊","机构邮件"]
    ids=["day1_binary","days3_binary","days3_time","days3_log","friends","mail_binary"]
    positions=np.arange(len(ids))
    axis=axes[0]
    for shift,model,title,color in zip([-.17,.17],["spectral","louvain"],["谱聚类（已知组数）","Louvain（自动分组）"],[teal,ocean]):
        values=data[data.method==model].set_index("graph").loc[ids,"ARI"]
        bars=axis.barh(positions+shift,values,height=.3,color=color,label=title)
        axis.bar_label(bars,fmt="%.2f",fontsize=9,padding=3)
    axis.set_yticks(positions,labels)
    axis.invert_yaxis()
    axis.set_xlim(0,1.18)
    axis.set_title("分组与已知标签的一致性（ARI）",fontsize=12)
    axis.legend(loc="lower center",bbox_to_anchor=(.43,-.28),ncol=2,fontsize=10,handlelength=1)
    loss=pd.read_csv("results/sparsity.csv")
    axis=axes[1]
    for field,color,label in zip(["coverage","ARI"],[ocean,rust],["有边人数占比","分组一致性"]):
        values=loss.groupby("fraction")[field]
        axis.plot(100*values.median().index,values.median(),color=color,label=label,marker="o",lw=2)
        axis.fill_between(100*values.median().index,values.quantile(.25),values.quantile(.75),color=color,alpha=.18)
    axis.set_xlim(1.8,110)
    axis.set_ylim(0,1.04)
    axis.set_xscale("log")
    axis.set_xticks([2,5,10,20,50,100],["2%","5%","10%","20%","50%","全部"])
    axis.set_title("随机保留部分接触边后的 Louvain 表现",fontsize=12)
    axis.grid(axis="y",alpha=.23)
    axis.legend(loc="lower center",bbox_to_anchor=(.5,-.28),ncol=2,fontsize=10)
    export(figure,"circles")


def vote_plot():
    data=pd.read_csv("results/wiki.csv")
    figure,axis=plt.subplots(figsize=(10.3,2.8),layout="constrained")
    positions=np.arange(5)
    for offset,period_name,title,color in zip([-.17,.17],["training","future"],["2003—2009 年","2010—2013 年"],[muted,teal]):
        values=data[data.period==period_name].gap*100
        bars=axis.bar(positions+offset,values,width=.32,color=color,label=title)
        axis.bar_label(bars,fmt="%.2f",padding=3,fontsize=10)
    axis.set_xticks(positions,["共投谱二分","共投近似最大割","正负票内积","扣除议案均值","历史支持率"])
    axis.axhline(0,color=muted,linewidth=.7)
    axis.set_ylim(-2.6,9.7)
    axis.set_title("组间分歧率减组内分歧率（百分点）",fontsize=12)
    axis.legend(loc="upper left",fontsize=10)
    export(figure,"votes")


if __name__=="__main__":
    maps()
    time_charts()
    monthly()
    circles()
    vote_plot()
