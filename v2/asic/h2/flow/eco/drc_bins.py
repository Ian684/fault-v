"""Bins a native DRT .drc report by 50 um cell and lists the involved nets (read-only). Usage: drc_bins.py <report>"""
import collections, re, sys
txt = open(sys.argv[1]).read()
viol = re.findall(r'violation type: (.*?)\n\s*srcs:(.*?)\n\s*bbox = \(([\d.]+), ([\d.]+)\) - \(([\d.]+), ([\d.]+)\) on Layer (\S+)', txt)
print('violations', len(viol))
bins = collections.Counter((int(float(v[2]) // 50) * 50, int(float(v[3]) // 50) * 50) for v in viol)
print('bins', bins.most_common(15))
print('types', collections.Counter((v[0], v[6]) for v in viol).most_common(8))
nets = collections.Counter(n for v in viol for n in re.findall(r'net:(\S+)', v[1]))
print('distinct nets', len(nets)); print(nets.most_common(10))
