"""Validate and package the fixed 2026-12-17 reproduction campaign."""
import csv
import hashlib
import json
import os
from pathlib import Path
import shutil
import zipfile
from collections import defaultdict
import numpy as np


def read(path):
    with Path(path).open(encoding='utf-8') as stream:
        return list(csv.DictReader(stream))


def mean(rows, field):
    return float(np.mean([float(r[field]) for r in rows]))


def main():
    root=Path('results/reproduction_20261217')
    rows=read(root/'trials.csv')
    duration=read('results/duration_20261217/trials.csv')
    formula=read('results/formula_audit_20261217.csv')
    engines=read('results/attack_engines_20261217.csv')
    assert [len(rows),len(duration),len(formula),len(engines)] == [1188,264,336,324]
    keys=[(r['source'],r['bps'],r['k'],r['seed'],r['attack'],r['factor']) for r in rows]
    assert len(set(keys))==len(keys)
    assert all(float(r['search_ber'])==0 for r in rows+duration if r['attack'] in ('NONE','PCM16'))
    assert all(int(r['outside_pcm'])==0 for r in rows+duration)
    for folder in (root,Path('results/duration_20261217')):
        manifest=json.loads((folder/'manifest.json').read_text())
        assert manifest['complete']
        for path,sha in manifest['inputs'].items():
            assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==sha
    # Independently compare old CLI output with the new paired runner.
    cross=read('results/crosscheck_20261217.csv')
    for r in cross:
        kw=json.loads(r['attack_params']); label=r['attack']; factor=kw.get('factor',1.)
        if label=='AM':label='AM08' if kw['gain']==.8 else 'AM12'
        elif label=='AWGN':label=f"AWGN{kw['snr_db']}"
        elif label=='MP3':label=f"MP3_{kw['bitrate']}"
        elif label=='CRP':label='CRP10'
        match=[x for x in rows if x['source']=='brahms.wav' and x['bps']=='30' and x['k']=='0.23' and x['seed']=='42' and x['attack']==label and float(x['factor'])==factor]
        assert len(match)==1
        field='search_ber' if r['use_search']=='True' else 'fixed_ber'
        assert abs(float(r['ber'])-float(match[0][field]))<1e-12
    # Engine comparison must reproduce identical default results, before comparing tools.
    for r in engines:
        if r['engine']!='librosa':continue
        match=[x for x in rows if all(x[k]==r[k] for k in ('source','bps','seed','attack')) and x['k']=='0.23' and float(x['factor'])==float(r['factor'])]
        assert len(match)==1 and abs(float(match[0]['search_ber'])-float(r['baseline']))<1e-12
    validation=dict(main_conditions=len(rows),duration_conditions=len(duration),formula_conditions=len(formula),engine_conditions=len(engines),
                    total_conditions=2112,old_cli_decoder_rows_checked=len(cross),engine_baseline_rows_checked=108,
                    clean_and_pcm16_conditions=sum(r['attack'] in ('NONE','PCM16') for r in rows+duration),
                    clean_and_pcm16_errors=0,input_hashes_valid=True,duplicate_conditions=0)
    (root/'validation.json').write_text(json.dumps(validation,indent=2),encoding='utf-8')
    out=Path('docs/reproduction_20261217');out.mkdir(exist_ok=True)
    for source,name in [(root/'trials.csv','trials.csv'),(root/'summary.csv','summary.csv'),
                        (root/'manifest.json','manifest.json'),(root/'validation.json','validation.json'),
                        (root/'comparison.png','comparison.png'),
                        (Path('results/formula_audit_20261217.csv'),'formula_audit.csv'),
                        (Path('results/attack_engines_20261217.csv'),'attack_engines.csv'),
                        (Path('results/duration_20261217/trials.csv'),'duration_trials.csv')]:
        shutil.copy2(source,out/name)
    os.environ['MPLCONFIGDIR']=str(root/'mpl-cache')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(1,2,figsize=(11,4))
    for ax,k in zip(axes,(.15,.23)):
        folder=root/f'example_k{k}'
        p=read(folder/'residuals.csv');c=json.loads((folder/'case.json').read_text())['result']
        ax.plot([float(x['factor']) for x in p],[float(x['residual']) for x in p])
        ax.axvline(1.2,color='green',linestyle='--',label='Target and selected frequency')
        ax.set(title=f"k={k}; search BER={100*c['search_ber']:.2f}%",xlabel='Candidate frequency factor',ylabel='Eq.28 residual')
        ax.grid(alpha=.2);ax.legend(fontsize=8)
    fig.suptitle('Single reproducible case: Brahms, 10 s, 30 bps, seed 42, PSM 1.2')
    fig.tight_layout();fig.savefig(out/'case_residuals.png',dpi=160);plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(11,4),sharey=True)
    for ax,rate in zip(axes,('30','40')):
        for j,engine in enumerate(('librosa','rubberband','rubberband_smooth')):
            values=[100*mean([r for r in engines if r['engine']==engine and r['bps']==rate and r['attack']==a],'baseline') for a in ('PSM','TSM')]
            ax.bar(np.arange(2)+(j-1)*.25,values,width=.25,label=engine)
        ax.set_xticks([0,1],['PSM','TSM']);ax.set_title(f'{rate} bps');ax.set_ylabel('BER (%)');ax.grid(axis='y',alpha=.2)
    axes[0].legend(fontsize=8);fig.suptitle('Same encoder/decoder, six tracks, seed 42, four factors; k=0.23')
    fig.tight_layout();fig.savefig(out/'engines.png',dpi=160);plt.close(fig)
    lines=['# 论文复现阶段报告：本机实跑（2026-12-17）','',
      '本轮完成替代音乐上的核心算法、常见攻击、失同步攻击及诊断实验。结果显示部分机制有效，但不能声称完整复现论文性能。没有根据测试结果更改默认算法或挑选最有利设置。','',
      '## 1. 本轮实际完成','',
      '- 1,188 个主实验条件：6 首音乐 × 2 档速率 × 3 个种子；k=0.15 测无攻击、PCM16、PSM/TSM，k=0.23 加常见攻击、JIT 和裁剪。每条同时输出固定/搜索/已知频率三种结果。',
      '- 264 个时长条件：同一首 fishin 从第 5 秒起截取 10/30/60/120 秒；两档强度、两档速率、seed42。片段重叠，不能视为独立歌曲，也不能把差异只归因于时长。',
      '- 336 个公式解释对照：fishin 10/30 秒、2N/N 频段映射、nearest/rounded_positive、两档速率、三个种子。所有组沿用均值 Gamma。',
      '- 324 个攻击工具条件：6 首音乐、30/40 bps、seed42、librosa/Rubber Band 默认/Rubber Band smooth；本报告仅统计原始默认解码器，额外校正结果留在原始 CSV 中。',
      '- 原有 64 项 unittest 全部通过；新旧实验入口的 44 条解码记录一致；108 条 librosa 工具对照与主实验一致。',
      '- 主实验与时长实验的 176 个无攻击/PCM16 条件均正确读回，嵌入浮点波形均未越界。此处不是所有攻击都通过。','',
      '## 2. 实现与实验约定','',
      '当前基线采用 DCT-II 正交归一化、2N 物理频段、低频特征均值 Gamma、nearest 正量化标记、正文式（28）归一化残差、Logistic 置乱与异或。求和/均值、下标与式（17）–（18）的解释仍待作者确认。诊断用目标频率不参与自动搜索。','',
      '采样率 44.1 kHz；30/40 bps；搜索 [0.5,1.5] 步长 0.02；PSM/TSM 0.8/0.9/1.1/1.2；主实验 seeds42/43/44。输入为 PCM16，嵌入和攻击在 float64 中进行，PCM16 往返另列。PSM 保时长，TSM 保音高；TSM 的目标频率因子取 1，而非播放速率。','',
      '六曲为 librosa HQ 示例 brahms/choice/fishin/nutcracker/pistachio/vibeace，各取 5–15 秒、混为单声道、峰值规范为 0.8。时长及公式实验使用 fishin 原幅度。不是论文六曲风原数据；无原文外部基线和本轮 ODG，不与原文作严格同数据优劣比较。','',
      '## 3. 主结果','',
      'BER 为百分比。各曲等权；同一曲内种子和攻击倍数等权。已知频率列仅用于诊断。','',
      '|k|bps|攻击|固定频段|残差搜索|已知频率（诊断）|','|---|---|---|---:|---:|---:|']
    summary=read(root/'summary.csv')
    for r in summary:
        if r['attack'] in ('PSM','TSM'):
            lines.append(f"|{r['k']}|{r['bps']}|{r['attack']}|{100*float(r['fixed_ber']):.2f}|{100*float(r['search_ber']):.2f}|{100*float(r['oracle_ber']):.2f}|")
    lines += ['', '![主结果](reproduction_20261217/comparison.png)','',
      'k=0.23 的常见攻击：','', '|攻击|30 bps 搜索 BER|40 bps 搜索 BER|','|---|---:|---:|']
    for attack in ('NONE','PCM16','AM08','AM12','RS','LPF','RQ','AWGN15','AWGN20','AWGN25','MF','MP3_64','MP3_128','JIT','CRP10'):
        values=[100*float(next(r for r in summary if r['k']=='0.23' and r['bps']==rate and r['attack']==attack)['search_ber']) for rate in ('30','40')]
        lines.append(f'|{attack}|{values[0]:.2f}|{values[1]:.2f}|')
    lines += ['', '## 4. 一个可以亲自检查的案例','',
      'Brahms，10 秒、300 bit、seed42、k=0.23、PSM1.2：固定 BER=26%，搜索 BER=13.67%；选中因子恰为 1.2，已知频率 BER 也为 13.67%。相关系数由约 0.9005 升到 0.9655，步长为无攻击参考的约 0.7254 倍。因此此例中搜索机制确实有帮助，但定位正确仍无法完全解码。不能将所有误码归因于搜索步长。','',
      '音频、比特串、参数、逐候选残差和特征数组位于 `results/reproduction_20261217/example_k0.23/`。另保留 k=0.15 的同案例。','',
      '![残差](reproduction_20261217/case_residuals.png)','',
      '## 5. 攻击工具对照','',
      '编码器和默认解码器固定，只换攻击工具；各工具都保留，不按 BER 选最佳。种子只有 42，不能直接与三种子主表比较均值。','',
      '|工具|PSM 30|PSM 40|TSM 30|TSM 40|','|---|---:|---:|---:|---:|']
    for engine in ('librosa','rubberband','rubberband_smooth'):
        v=[100*mean([r for r in engines if r['engine']==engine and r['attack']==attack and r['bps']==rate],'baseline') for attack,rate in [('PSM','30'),('PSM','40'),('TSM','30'),('TSM','40')]]
        lines.append('|'+engine+'|'+'|'.join(f'{x:.2f}' for x in v)+'|')
    lines += ['', '![工具对照](reproduction_20261217/engines.png)','',
      '工具差异显著影响结果，但尚未确认作者工具，也不能据此宣称已达到论文表现。','',
      '## 6. 公式解释与时长对照','',
      'fishin 10 秒，k=0.23，两个速率与三个种子等权；PSM/TSM 再对四个倍数等权。','',
      '|下标|量化|15 dB 噪声|PSM|TSM|裁剪|','|---|---|---:|---:|---:|---:|']
    for mapping in ('2N','N'):
        for mode in ('nearest','rounded_positive'):
            v=[100*mean([r for r in formula if r['seconds']=='10' and r['mapping']==mapping and r['mode']==mode and r['attack']==attack],'ber') for attack in ('AWGN15','PSM','TSM','CRP')]
            lines.append('|'+mapping+'|'+mode+'|'+'|'.join(f'{x:.2f}' for x in v)+'|')
    lines += ['', 'N 解释在本片段明显改善加噪结果，但没有同时解决变调、变速和裁剪；两种量化造成的音质代价也不同，不能仅依误码率选版本。原始 CSV 保留 SNR。','',
      '|时长|PSM|TSM|15 dB 噪声|裁剪|','|---|---:|---:|---:|---:|']
    for seconds in (10,30,60,120):
        v=[100*mean([r for r in duration if r['source']==f'fishin_{seconds}s.wav' and r['k']=='0.23' and r['attack']==attack],'search_ber') for attack in ('PSM','TSM','AWGN15','CRP10')]
        lines.append(f'|{seconds}s|'+'|'.join(f'{x:.2f}' for x in v)+'|')
    lines += ['', '## 7. 复跑与局限','',
      '以下 PowerShell 命令在仓库根目录运行。使用现有独立 Python 3.11 环境；输出目录须未存在。','',
      '```powershell', '$py = ".\\results\\compat-venv\\Scripts\\python.exe"',
      '$env:LIBROSA_DATA_DIR = "$PWD/data/librosa"',
      '& $py -m experiments.prepare_holdout',
      '$clips = (Get-ChildItem data/holdout/*.wav).FullName',
      '& $py -m experiments.reproduce_core @clips --output results/reproduction_new --workers 3',
      '& $py -m unittest discover -s tests -q', '```','',
      '时长准备调用 experiments.prepare_audio，从 data/librosa 的 fishin 源音频 start=5 截取 10/30/60/120 秒。公式对照命令：','',
      '```powershell', '& $py -m experiments.audit_paper_choices data/duration/fishin_10s.wav data/duration/fishin_30s.wav --output results/formula_new.csv',
      '& $py -m experiments.compare_temporal @clips --seeds 42 --workers 3 --output results/engines_new.csv','```','',
      '本轮没有可用的 MATLAB/PQevalAudio 后端，因此未生成新 ODG。输入曲目和攻击实现没有与作者完全对齐；Fig.4/5 仅提供相关性和定位诊断，未完成其原始参数网格；没有复现外部方法。已知频率是诊断额外信息，不能当作正式成绩。测试通过不等于论文结果复现成功。','',
      '下一步应优先核实公式与一个作者数值案例；当前证据已把问题收窄到频带定位、特征/步长扰动、攻击工具和公式解释，而非缺少嵌入/提取代码。','',
      '数据和版本清单：[manifest](reproduction_20261217/manifest.json)；验证记录：[validation](reproduction_20261217/validation.json)；逐条件结果：[trials](reproduction_20261217/trials.csv)。']
    Path('docs/reproduction_20261217.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    archive=Path('results/reproduction_evidence_20261217.zip')
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
        paths=[Path('docs/reproduction_20261217.md'),*out.glob('*'),*Path('core').glob('*.py'),*Path('attacks').glob('*.py'),Path('config.py'),*Path('metrics').glob('*.py'),*Path('experiments').glob('*.py'),Path('requirements-tooling.txt'),Path('data/holdout/inputs.json'),*Path('data/duration').glob('*.json'),Path('results/crosscheck_20261217.csv'),Path('results/duration_20261217/manifest.json')]
        paths += list(root.glob('example*/*.json'))+list(root.glob('example*/*.csv'))+list(root.glob('example*/*.npz'))
        for p in paths:z.write(p,p.as_posix())
    print(json.dumps(validation,indent=2));print(archive)


if __name__=='__main__':main()
