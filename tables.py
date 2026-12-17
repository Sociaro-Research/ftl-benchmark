"""Rebuild the Markdown tables from the numeric ledger."""
from __future__ import annotations

import argparse
from rank import (FTL, GROUPS, HERE, METRICS, NAMES, LOWER, board, load,
                  methods, omit_scenes, order, paired, scene)

TITLES = {
    'full': 'All 36 inputs',
    'x3': '720p to 4K',
    'x6': '360p to 4K',
    'pilot': 'Three direct 3× inputs',
    'pruna5': 'Five inputs including both Pruna modes',
    'pruna6': 'Six inputs including Pruna Turbo',
}
RULES = ('↑ Higher is better. ↓ Lower is better. Bold numbers have the best mean in their '
         'column. Rows are alphabetical. The PSNR columns are in dB. Parentheses give place. '
         'Every input gets equal weight. Rankings use the full recorded precision.')


def display(k, value):
    decimals = 6 if k in ('ssim', 'ms-ssim', 'lpips-alex') else 4
    return f'{value:.{decimals}f}'


def label(k):
    return METRICS[k] + (' ↓' if k in LOWER else ' ↑')


def overview(rows):
    """The compact table on the repository front page."""
    boards = [board(rows, GROUPS[k]) for k in ('full', 'pilot')]
    lines = [
        '| Metric | FTL · 36 inputs | Place | Best other method · 36 | '
        'FTL · 3 inputs | Place | Best other method · 3 |',
        '| --- | ---: | ---: | --- | ---: | ---: | --- |',
    ]
    for k in METRICS:
        cells = [label(k)]
        for b in boards:
            rival = next(m for m in order(b, k) if m != FTL)
            result = b[FTL][k]
            place = f"{result['rank']}/{len(b)}"
            if result['rank'] == 1:
                place = f'**{place}**'
            other = NAMES[rival] + ' · ' + display(k, b[rival][k]['value'])
            cells.extend((display(k, result['value']), place, other))
        lines.append('| ' + ' | '.join(cells) + ' |')
    return '\n'.join(lines)


def table_for(b):
    lines = [
        '| Method | ' + ' | '.join(map(label, METRICS)) + ' |',
        '| --- |' + ' ---: |' * len(METRICS),
    ]
    for m in sorted(b, key=lambda x: NAMES[x].casefold()):
        cells = [NAMES[m]]
        for k in METRICS:
            score = display(k, b[m][k]['value'])
            rank = b[m][k]['rank']
            cells.append(f'**{score} (1)**' if rank == 1 else f'{score} ({rank})')
        lines.append('| ' + ' | '.join(cells) + ' |')
    return '\n'.join(lines)


def sensitivity(rows, clips):
    b = board(rows, clips)
    dropped = omit_scenes(rows, clips)
    lines = [
        '| Metric | FTL place | Best other method | FTL minus other | FTL W/T/L | Place range |',
        '| --- | ---: | --- | ---: | ---: | ---: |',
    ]
    for k in METRICS:
        rival = next(m for m in order(b, k) if m != FTL)
        result = paired(rows, clips, rival, k)
        delta = result['delta']
        counts = '/'.join(str(result[q]) for q in ('wins', 'ties', 'losses'))
        ranks = [v[k]['rank'] for v in dropped.values()]
        span = str(min(ranks)) if min(ranks) == max(ranks) else f'{min(ranks)}–{max(ranks)}'
        lines.append(f"| {label(k)} | {b[FTL][k]['rank']} | {NAMES[rival]} | "
                     f"{delta:+.6f} | {counts} | {span} |")
    return '\n'.join(lines)


def by_scene(rows, clips):
    """FTL's mean and position among an unchanged set of complete methods."""
    names = {'bigbuckbunny': 'Big Buck Bunny', 'daydreamer': 'Daydreamer',
             'giftmord': 'Giftmord', 'sparks15': 'Sparks15', 'vegetables': 'Vegetables',
             'water': 'Water'}
    cohort = methods(clips)
    lines = [
        '| Scene | ' + ' | '.join(map(label, METRICS)) + ' |',
        '| --- |' + ' ---: |' * len(METRICS),
    ]
    for s, name in names.items():
        subset = [c for c in clips if scene(c) == s]
        positions = board(rows, subset, cohort)[FTL]
        cells = [name]
        for k, item in positions.items():
            value = f"{display(k, item['value'])} ({item['rank']})"
            cells.append(f'**{value}**' if item['rank'] == 1 else value)
        lines.append('| ' + ' | '.join(cells) + ' |')
    return '\n'.join(lines)


def render(rows):
    sections = ['# Results by metric', RULES,
                'The place range drops one source scene at a time, keeping the cohort fixed. '
                'W/T/L counts input-level wins, ties and losses for FTL against the strongest '
                'other method on the original group mean. A positive delta favors FTL except '
                'for LPIPS-Alex, where a negative delta favors FTL.',
                '[Methodology](METHODS.md) · [Numeric ledger](data/scores.csv) · '
                '[Reproduction guide](REPRODUCE.md)']
    for group, clips in GROUPS.items():
        b = board(rows, clips)
        sections.extend([
            '## ' + TITLES[group],
            f'{len(clips)} inputs from {len(set(map(scene, clips)))} scenes. '
            f'{len(methods(clips))} methods. Run `python3 rank.py --group {group}`.',
            table_for(b), '### FTL sensitivity on ' + group, sensitivity(rows, clips),
        ])
        if group in ('full', 'x3', 'x6'):
            sections.extend(['### FTL by source scene on ' + group,
                             f'Each row averages {len(clips) // 6} variants of one scene. '
                             'The rank in parentheses uses the same six methods.',
                             by_scene(rows, clips)])
    sections.append('## The three pilot inputs separately')
    for c in GROUPS['pilot']:
        sections.extend(['### ' + c, table_for(board(rows, [c]))])
    return '\n\n'.join(sections) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Compare the file with a fresh render')
    args = parser.parse_args()
    output = HERE / 'RESULTS.md'
    rows = load()
    result = render(rows)
    if args.check:
        if result != output.read_text(encoding='utf-8'):
            raise SystemExit('RESULTS.md differs from the ledger')
        if (HERE / 'README.md').read_text(encoding='utf-8').count(overview(rows)) != 1:
            raise SystemExit('README.md overview differs from the ledger')
        print('RESULTS.md and README.md tables match the numeric ledger')
    else:
        output.write_text(result, encoding='utf-8')


if __name__ == '__main__':
    main()
