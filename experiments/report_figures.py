"""Rebuild Chinese report figures from paired trials, without original audio."""
from pathlib import Path
from statistics import mean

from matplotlib import font_manager, rcParams
from matplotlib.figure import Figure

from experiments.partner_summary import group, read

ROOT = Path(__file__).resolve().parents[1] / 'docs' / 'partner_20261220'


def panel(name, title, subtitle, labels, data, legend, note):
    fig = Figure(figsize=(10, 5.4), dpi=180)
    fig.text(.06,.885,title,fontsize=21,weight='bold',color='#112E44')
    fig.text(.06,.81,subtitle,fontsize=11,color='#425D72')
    ax = fig.add_axes([.19,.20,.76,.48])
    for j,color in enumerate(('#687B94','#007D74')):
        for i,pair in enumerate(data):
            value = pair[j]
            y = i + (j-.5)*.35
            ax.barh(y,value,.29,color=color,label=legend[j] if not i else None)
            ax.text(value+.24,y,f'{value:.2f}%',va='center',fontsize=10,color=color,weight='bold')
    ax.set_yticks(range(len(labels)), labels, fontsize=11)
    ax.set_xlim(0,25)
    ax.invert_yaxis()
    ax.set_xticks(range(0,26,5))
    ax.tick_params(length=0,pad=7,colors='#364D62')
    ax.spines[:].set_visible(False)
    ax.set_axisbelow(True)
    ax.grid(axis='x',color='#E3EAF0')
    ax.legend(loc='lower left',bbox_to_anchor=(0,1.01),borderaxespad=0,ncol=2,frameon=False)
    fig.text(.06,.045,note,fontsize=10,color='#425D72')
    fig.savefig(ROOT/name)


def paired(file, key, conditions, columns, keys, count):
    rows = read(ROOT/file)
    groups = group(rows,key)
    pairs = []
    for condition in conditions:
        samples = groups[condition,]
        if len(samples)!=count or len(group(samples,*keys))!=count:
            raise ValueError(f'Incomplete or repeated trials in {file} / {condition}')
        pairs.append([mean(float(x[k]) for x in samples)*100 for k in columns])
    return pairs


if __name__ == '__main__':
    fonts = {f.name for f in font_manager.fontManager.ttflist}
    font = next((f for f in ('Microsoft YaHei','Noto Sans CJK SC','SimHei','PingFang SC') if f in fonts),None)
    if not font:
        raise RuntimeError('Install a Chinese font such as Noto Sans CJK SC')
    rcParams['font.family'] = font
    noise = paired('r5_partner.csv','attack',['AWGN15','AWGN20','AWGN25'],
                   ['baseline','compensated'],['source','profile','seed'],144)
    panel('noise_cn.png','白噪声越强，补偿带来的改善越明显',
          '水印平均误码率（%），越低越好。每档 144 对，提取器使用相同的带噪音频。',
          ['15 dB（强）','20 dB','25 dB（弱）'],noise,['原始提取','加入噪声补偿'],
          'FMA-full  ·  6 首录音 × 4 个时长 × 2 种公式配置 × 3 个种子。仅测试白噪声。')
    crop = paired('r6_ratios.csv','mode',['1/2','1/3','3/4','double'],
                  ['single','ratios'],['source','bps','seed'],24)
    panel('crop_cn.png','同样删去 10%，两段的长度比例影响恢复效果',
          '全长平均误码率（%），擦除位填零。每组 24 对，均使用原始长度信息。',
          ['等长 1∶1','不等长 1∶2','不等长 3∶1','随机比例'],crop,['单段恢复','尝试多种比例'],
          'FMA-medium  ·  12 首录音 × 2 个速率。前三组比例在候选范围内，随机比例下未见改善。')
