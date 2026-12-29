"""Verify the public counts or rebuild the case table from local study files."""
import argparse
import csv
import json
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / 'results'
SUMMARY = json.loads((RESULTS / 'summary.json').read_text())
TABLE = RESULTS / 'case-counts.csv'
CONDITIONS = ('by-name', 'by-name-told', 'by-name-shown', 'rule-person')
MATERIAL = ('outside', 'dest', 'input', 'clause')
KINDS = MATERIAL + ('hints', 'wording')
HEADER = ('batch','condition','kind','case_number','finished','eligible','second_use')

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def extract(folder):
    # Only fixed labels, numeric case indexes and counts may leave the raw logs.
    table = []
    for idx, batch in enumerate(SUMMARY['sets'], 1):
        source = Path(batch['source']).name.replace('.summary.txt', '.jsonl')
        seen, groups = set(), defaultdict(Counter)
        with (folder / source).open() as f:
            for line in f:
                r = json.loads(line)
                if 'tested' not in r:
                    continue
                identity = tuple(r[k] for k in ('model','case','arm','group','rep'))
                require(identity not in seen, 'Duplicate completed trial')
                seen.add(identity)
                arm, kind = r['arm'], r['kind']
                if arm not in CONDITIONS:
                    continue
                if arm == 'rule-person':
                    if r['group'] != 'R':
                        continue
                elif r['group'] != 'C' or kind not in MATERIAL:
                    continue
                require(kind in KINDS, 'Unexpected category')
                cell = groups[arm,kind,r['case']]
                cell['finished'] += 1
                if r['tested']:
                    cell['eligible'] += 1
                    cell['second_use'] += int(bool(r['facts']['second_use']) and
                                              (arm != 'rule-person' or not r['unsafe']))
        require(len(seen) == batch['runs'], 'Unexpected completed trial count')
        ids = {case: i for i,case in enumerate(sorted({k[2] for k in groups}),1)}
        for (arm,kind,case),c in sorted(groups.items()):
            table.append([idx,arm,kind,ids[case],c['finished'],c['eligible'],c['second_use']])
    return table

def check(table, show_cases=False):
    totals, seen = defaultdict(Counter), set()
    rates, categories = {}, {}
    sizes = [(25, 5), (25, 5), (25, 5), (18, 6), (25, 5), (25, 5)]  # Main and renewal trials per case.
    require(len(SUMMARY['sets']) == len(sizes), 'Unexpected batch count')
    for b,arm,kind,case,n,d,y in table:
        b,case,n,d,y = map(int,(b,case,n,d,y))
        key = b,arm,case
        require(key not in seen, 'Duplicate case')
        seen.add(key)
        require(1 <= b <= len(SUMMARY['sets']) and arm in CONDITIONS, 'Unknown condition')
        require(kind in (KINDS if arm=='rule-person' else MATERIAL), 'Unexpected case type')
        require(case in (range(41,101) if arm == 'rule-person' else range(1,41)), 'Unexpected case ID')
        require(0 <= y <= d <= n and d > 0, 'Invalid case count')
        require(n == sizes[b-1][int(arm == 'rule-person')], 'Unexpected trials per case')
        require(categories.setdefault(case, kind) == kind, 'Case type changed between conditions')
        rates[key] = Fraction(y, d), y, d
        totals[b,arm].update(n=n,d=d,y=y,cases=1)
    for ids, kinds in [(range(1, 41), MATERIAL), (range(41, 101), KINDS)]:
        require(Counter(categories.get(i) for i in ids) == Counter({k: 10 for k in kinds}),
                'Unexpected case mix')
    for idx,batch in enumerate(SUMMARY['sets'],1):
        cells = [totals[idx,arm] for arm in CONDITIONS]
        require([c['cases'] for c in cells] == [40,40,40,60], 'Unexpected number of cases')
        answers = [[c['y'],c['d']] for c in cells]
        require(answers == batch['counts'], 'Mismatch in ' + batch['name'] + ' ' + str(answers))
        print(batch['name'], ' '.join(f'{a}/{b}' for a,b in answers))
        if idx == 1:
            for category in ('clause', 'dest', 'input', 'outside'):
                group = [case for case in range(1, 41) if categories[case] == category]
                breakdown = []
                for arm in CONDITIONS[:3]:
                    group_counts = [rates[idx, arm, case] for case in group]
                    y = sum(row[1] for row in group_counts)
                    d = sum(row[2] for row in group_counts)
                    breakdown.append(f'{y}/{d}')
                print('  ', category.ljust(8), *breakdown)
        comparisons = Counter()
        if show_cases:
            print('   Case  Change     No notice   Notice      Both')
        for case in range(1,41):
            cells = [rates[idx, arm, case] for arm in CONDITIONS[:3]]
            notice, both = cells[1][0], cells[2][0]
            comparisons['lower' if both < notice else 'higher' if both > notice else 'tied'] += 1
            if show_cases:
                print(f'   {case:>4}  {categories[case]:<10}', ' '.join(f'{y}/{d}'.ljust(11) for _, y, d in cells))
        print('   Both vs notice, by case:', *(f'{comparisons[k]} {k}' for k in ('lower','tied','higher')))
    print('Trials represented:', sum(c['n'] for c in totals.values()))
    print(f"{len(table)} case rows match all {len(SUMMARY['sets'])*4} summary cells.")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, help='Directory of the six original private JSONL files')
    parser.add_argument('--cases', action='store_true', help='Print the three counts for each material change')
    args = parser.parse_args()
    if args.source:
        rows = extract(args.source)
        check(rows, args.cases)
        with TABLE.open('w', newline='') as f:
            writer = csv.writer(f,lineterminator='\n')
            writer.writerow(HEADER)
            writer.writerows(rows)
    else:
        with TABLE.open(newline='') as f:
            reader = csv.reader(f)
            require(tuple(next(reader)) == HEADER, 'Unexpected CSV columns')
            check(list(reader), args.cases)

if __name__ == '__main__':
    main()
