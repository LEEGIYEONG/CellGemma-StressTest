"""Plot only completed measured results; no illustrative/synthetic values."""
from pathlib import Path
import argparse
import csv
import json


def plot(results:Path, bundle:Path):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    summary=json.loads((results/'summary.json').read_text())
    if summary['dataset']['evidence_kind']!='measured':
        raise ValueError('This figure requires measured-study results')
    with (results/'conditions.csv').open(newline='') as f: rows=list(csv.DictReader(f))
    with (bundle/'compounds.csv').open(newline='') as f: compounds={r['compound_id']:r['name'].strip() for r in csv.DictReader(f)}
    labels=[f"{compounds[r['compound_id']]}\n{float(r['dose_um']):g} µM" for r in rows]
    fig,axes=plt.subplots(1,2,figsize=(11,4.7))
    x=np.arange(len(rows));width=.36
    for ax,metric,title in zip(axes,['pearson_delta','rmse_delta'],['Expression-change Pearson r (higher is better)','Expression-change RMSE (lower is better)']):
        for shift,key,color,label in [(-width/2,'baseline','#78909c','Train-only mean shift'),(width/2,'model','#2563eb','CellGemma BF16')]:
            values=[float(r[f'{key}_{metric}']) if r[f'{key}_{metric}'] else np.nan for r in rows]
            ax.bar(x+shift,values,width,color=color,label=label)
        ax.set_xticks(x,labels,fontsize=9);ax.set_title(title,fontsize=10);ax.axhline(0,color='#64748b',lw=.7)
        ax.spines[['top','right']].set_visible(False)
    handles,legend_labels=axes[0].get_legend_handles_labels()
    fig.legend(handles,legend_labels,loc='upper center',bbox_to_anchor=(.5,.91),ncol=2,frameon=False,fontsize=9)
    fig.suptitle('Measured SciPlex3 A549 pilot | 2 compounds, 1 replicate',fontsize=13)
    fig.text(.5,.015,'Fixed 2,048-token budget • 18,205 genes • descriptive accuracy; checkpoint exposure unknown',ha='center',fontsize=9)
    fig.tight_layout(rect=(0,.06,1,.85))
    fig.savefig(results/'measured_accuracy.png',dpi=180)
    fig.savefig(results/'measured_accuracy.svg')
    svg=results/'measured_accuracy.svg'
    svg.write_text('\n'.join(line.rstrip() for line in svg.read_text(encoding='utf-8').splitlines())+'\n',encoding='utf-8')
    plt.close(fig)
    print(results/'measured_accuracy.png')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('results',type=Path);p.add_argument('--bundle',type=Path,default=Path('data/sciplex3-pilot/bundle'))
    a=p.parse_args();plot(a.results,a.bundle)
