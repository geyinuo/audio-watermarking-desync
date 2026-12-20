"""Render the R5 and R6 paired comparisons from the published tables."""
from pathlib import Path
from statistics import mean
from matplotlib.figure import Figure
from experiments.partner_summary import read


def plot(folder):
    noise = read(folder/'noise.csv')
    crop = read(folder/'crop.csv')
    fig = Figure(figsize=(11, 4.6), layout='constrained')
    left, right = fig.subplots(1, 2)
    for ax, rows, key, labels, fields, names, title in [
        (left, noise, 'attack', ['AWGN15','AWGN20','AWGN25','RQ','MP3_64'],
         ['before_pct','after_pct'], ['Baseline','Noise compensation'], 'FMA-full  /  144 pairs per condition'),
        (right, crop, 'position', ['start','middle','end','random','double'],
         ['baseline_pct','zero_fill_pct'], ['Baseline','Recovery + zero fill'], 'FMA-medium  /  10% deleted, 72 pairs per position')]:
        for j, field in enumerate(fields):
            for i, label in enumerate(labels):
                v = mean(float(row[field]) for row in rows if row[key] == label)
                y = i+(j-.5)*.36
                ax.barh(y, v, height=.32, color=['#526582','#008878'][j], label=names[j] if not i else None)
                ax.text(v+(.25 if ax is left else .65), y, f'{v:.2f}', va='center', fontsize=9)
        ax.set_yticks(range(len(labels)), labels)
        ax.invert_yaxis()
        ax.set_xlim(0, 25 if ax is left else 61)
        ax.set_title(title, fontsize=11, loc='left')
        ax.set_xlabel('Mean bit error rate (%)')
        ax.legend(loc='upper center', bbox_to_anchor=(.5,-.15), ncol=2, frameon=False)
        ax.spines[['top','right']].set_visible(False)
    fig.savefig(folder/'paired.png', dpi=160)


if __name__ == '__main__':
    plot(Path('docs/partner_20261220'))
