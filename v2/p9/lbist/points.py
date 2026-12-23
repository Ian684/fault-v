"""Test points of lbist.cpp (node numbers) as pins of the netlist, for insert.py: python3 points.py <prefix of the base network> <x.points> <out.json>"""
import collections
import json
import sys

net = open(sys.argv[1] + ".net").read().split("\n")
sites = net[1 + int(net[0].split()[0])].split()
name = dict(zip(sites, json.load(open(sys.argv[1] + ".json"))["names"]))
points = dict(control=[], observe=[])
for line in open(sys.argv[2]):
    kind, node = line.split()
    points["observe" if kind == "observe" else "control"].append(name[node] if kind == "observe" else [name[node], kind])
json.dump(points, open(sys.argv[3], "w"), indent=0)
print({k: len(v) for k, v in points.items()}, collections.Counter(k for _, k in points["control"]))
