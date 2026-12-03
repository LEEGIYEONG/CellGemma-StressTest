"""Render the README chart from published result summaries (requires matplotlib)."""
from pathlib import Path
import json


def main():
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np

    root=Path(__file__).resolve().parents[1]
    paths=['sciplex3-pilot-v1','sciplex3-rep2-controls30','sciplex3-rep2-controls240']
    studies=[json.loads((root/'results'/p/'summary.json').read_text()) for p in paths]
    labels=['Rep1 / pooled C30','Rep2 / matched C30','Rep2 / matched C240']
    colors=['#667785','#146C94']
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'svg.hashsalt':'cellgemma-readme'})
    fig,axes=plt.subplots(1,2,figsize=(12,4.8),facecolor='#FAFCFD')
    y=np.arange(3)
    for ax,metric,title,maximum in zip(axes,['pearson_delta','rmse_delta'],
        ['Expression-change correlation  /  higher is better','Expression-change RMSE  /  lower is better'],[.82,.073]):
        ax.set_facecolor('#FAFCFD')
        for offset,key,color,label in [(-.17,'baseline_mean',colors[0],'Mean shift'),(.17,'model_mean',colors[1],'CellGemma BF16')]:
            values=[next(r for r in s['summary_metrics'] if r['metric']==metric)[key] for s in studies]
            bars=ax.barh(y+offset,values,height=.29,color=color,label=label,zorder=3)
            for i,(bar,value) in enumerate(zip(bars,values)):
                if key=='model_mean' and i>0:bar.set_hatch('///');bar.set_edgecolor('#093D54')
                ax.text(value+maximum*.012,bar.get_y()+bar.get_height()/2,f'{value:.4f}',va='center',fontsize=9,color='#243744')
        ax.set_yticks(y,labels if metric=='pearson_delta' else ['']*3)
        ax.invert_yaxis();ax.set_xlim(0,maximum);ax.set_title(title,loc='left',fontsize=11,pad=16)
        ax.spines[['top','right','left']].set_visible(False);ax.spines['bottom'].set_color('#CDD6DD')
        ax.tick_params(axis='y',length=0,pad=12);ax.grid(axis='x',color='#E1E8EC',zorder=0)
    fig.suptitle('CellGemma and mean shift: measured pilot results',x=.035,ha='left',fontsize=18,fontweight='bold',color='#163347')
    handles,names=axes[0].get_legend_handles_labels()
    fig.legend(handles,names,loc='upper right',bbox_to_anchor=(.97,.87),ncol=2,frameon=False,fontsize=10)
    fig.text(.035,.035,'2 test compounds · 4 conditions per protocol · equal compound weights\nHatching: 2 of 4 generations reached the token cap. Rep2 arms are dependent; checkpoint exposure is unknown.',fontsize=9,color='#4F6371')
    fig.subplots_adjust(left=.185,right=.97,top=.69,bottom=.22,wspace=.12)
    output=root/'docs/assets';output.mkdir(parents=True,exist_ok=True)
    fig.savefig(output/'pilot-comparison.png',dpi=180,facecolor=fig.get_facecolor())
    fig.savefig(output/'pilot-comparison.svg',facecolor=fig.get_facecolor(),metadata={'Date':None})
    p=output/'pilot-comparison.svg';p.write_text('\n'.join(l.rstrip() for l in p.read_text(encoding='utf-8').splitlines())+'\n',encoding='utf-8')
    plt.close(fig)
    print('Rendered README chart from three published summaries')


if __name__=='__main__':main()
