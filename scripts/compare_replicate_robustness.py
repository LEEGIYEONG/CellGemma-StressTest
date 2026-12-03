"""Compare completed protocol arms without pooling dependent generations as new replicates."""
from pathlib import Path
import argparse
import csv
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from cellgemma_stresstest.data import write_json,write_csv


def compare(first,small,large,output):
    if output.exists():raise ValueError('Choose a fresh comparison directory')
    studies=[('rep1 pooled controls30',first),('rep2 plate controls30',small),('rep2 plate controls240',large)]
    loaded=[(label,path,json.loads((path/'summary.json').read_text())) for label,path in studies]
    priors={s['analysis']['prior_sha256'] for _,_,s in loaded}
    revisions={s['prediction']['model_revision'] for _,_,s in loaded}
    genes={s['n_genes'] for _,_,s in loaded}
    weights={s['input_hashes']['pathways.csv'] for _,_,s in loaded}
    if len(priors)!=1 or len(revisions)!=1 or genes!={18205} or len(weights)!=1:
        raise ValueError('Protocol comparison requires the frozen prior, model, gene space and pathway weights')
    summary_rows=[];condition_rows=[]
    for label,path,s in loaded:
        if s['dataset']['evidence_kind']!='measured' or s['n_test_conditions']!=4:
            raise ValueError('Unexpected study scope')
        if s['prediction']['max_new_tokens']!=2048 or s['prediction']['seed']!=42:
            raise ValueError('Generation settings differ from the frozen protocol')
        for metric in s['summary_metrics']:
            if metric['n_compounds']!=2:raise ValueError('Expected the same two compound units')
            summary_rows.append(dict(protocol=label,metric=metric['metric'],model=metric['model_mean'],
                mean_shift=metric['baseline_mean'],model_minus_baseline=metric['model_minus_baseline'],
                n_compounds=2,n_conditions=4,truncated_predictions=s['prediction'].get('truncated_samples',0),
                discarded_tokens=s['prediction'].get('discarded_output_tokens',0)))
        with (path/'conditions.csv').open(newline='') as stream:
            for row in csv.DictReader(stream):
                condition_rows.append(dict(protocol=label,condition_id=row['condition_id'],compound_id=row['compound_id'],
                    dose_um=row['dose_um'],model_r=row['model_pearson_delta'],baseline_r=row['baseline_pearson_delta'],
                    gain_r=row['gain_pearson_delta'],model_rmse=row['model_rmse_delta'],baseline_rmse=row['baseline_rmse_delta']))
    output.mkdir(parents=True)
    write_csv(output/'metrics.csv',summary_rows);write_csv(output/'conditions.csv',condition_rows)
    warning=['Two compounds only; do not claim population-level superiority or independent OOD.',
             'Rep2 arms have identical treated profiles and nested controls; they are dependent sensitivity conditions.',
             'Rep1-to-rep2 differences combine replicate, plate matching and treated-cell sampling changes.',
             'One stochastic generation per condition; generation variability is unresolved.',
             'Capped outputs are fixed-budget predictions, not verified complete response sequences.']
    write_json(output/'comparison.json',dict(protocols=[x[0] for x in studies],frozen_prior_sha256=next(iter(priors)),
        model_revision=next(iter(revisions)),summary=summary_rows,limitations=warning))
    lines=['# Control and source-replicate sensitivity','',
           '| Protocol | Gene-change r: model / mean shift | r difference | RMSE: model / mean shift | Capped /4 |',
           '| --- | --- | --- | --- | --- |']
    for label,_,s in loaded:
        metrics={r['metric']:r for r in s['summary_metrics']};r=metrics['pearson_delta'];e=metrics['rmse_delta']
        lines.append(f"| {label} | {r['model_mean']:.6f} / {r['baseline_mean']:.6f} | {r['model_minus_baseline']:+.6f} | {e['model_mean']:.6f} / {e['baseline_mean']:.6f} | {s['prediction'].get('truncated_samples',0)} |")
    lines.extend(['','## Limits','']+[f'- {x}' for x in warning])
    (output/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print('\n'.join(lines[:8]))
    plot(output,loaded)


def plot(output,loaded):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    fig,axes=plt.subplots(1,2,figsize=(11,5))
    x=np.arange(3);width=.36
    labels=['rep1\npooled C30','rep2\nplate C30','rep2\nplate C240']
    for ax,metric,title in zip(axes,['pearson_delta','rmse_delta'],['Expression-change Pearson r','Expression-change RMSE']):
        for offset,key,color,name in [(-width/2,'baseline_mean','#78909c','Train-only mean shift'),(width/2,'model_mean','#2563eb','CellGemma BF16')]:
            values=[next(m for m in s['summary_metrics'] if m['metric']==metric)[key] for _,_,s in loaded]
            bars=ax.bar(x+offset,values,width,color=color,label=name)
            if key=='model_mean':
                for bar,(_,_,s) in zip(bars,loaded):
                    if s['prediction'].get('truncated_samples',0):bar.set_hatch('//')
        ax.set_xticks(x,labels);ax.set_title(title,fontsize=11);ax.axhline(0,color='#64748b',lw=.7)
        ax.spines[['top','right']].set_visible(False)
    h,l=axes[0].get_legend_handles_labels();fig.legend(h,l,loc='upper center',bbox_to_anchor=(.5,.90),ncol=2,frameon=False)
    fig.suptitle('Fixed-prior protocol sensitivity | two compounds',fontsize=14)
    fig.text(.5,.015,'Hatching: at least one capped generation. Dependent arms; no independent OOD or significance claim.',ha='center',fontsize=9)
    fig.tight_layout(rect=(0,.05,1,.84));fig.savefig(output/'robustness.png',dpi=180);fig.savefig(output/'robustness.svg');plt.close(fig)
    p=output/'robustness.svg';p.write_text('\n'.join(line.rstrip() for line in p.read_text(encoding='utf-8').splitlines())+'\n',encoding='utf-8')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--first',type=Path,default=Path('runs/measured-pilot-verified'))
    p.add_argument('--small',type=Path,default=Path('runs/rep2-controls30-verified'))
    p.add_argument('--large',type=Path,default=Path('runs/rep2-controls240-verified'))
    p.add_argument('--output',type=Path,default=Path('runs/replicate-robustness-comparison'))
    a=p.parse_args();compare(a.first,a.small,a.large,a.output)
