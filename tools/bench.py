#!/usr/bin/env python3
"""Compare two private, local Herdr pairs with the same installed hc client."""
import hashlib
import json
from pathlib import Path
from statistics import median
import subprocess
import sys
import time
import trial
from trial import require, wait_for

# 128 turns: one working at setup, 127 done/working pairs and a final done.
BURST = r'''r(){ printf '\033]7501;state=%s:app=trial\007' "$1"; }
r working; read start || exit 1; i=0
while [ "$i" -lt 127 ]; do r done; r working; i=$((i+1)); done
r done; read end'''


def sample(pid):
    rss, cpu = subprocess.check_output(['/bin/ps', '-o', 'rss=,time=', '-p', str(pid)], text=True).split()
    minutes, seconds = cpu.split(':')
    return int(rss), int(minutes)*60 + float(seconds)


def run(folder):
    # Only this process's trial module uses the reference path. Set before
    # constructing the private environment and keep it through cleanup.
    trial.BIN = folder
    trial.APP = app = folder/'herdr-app'
    core = folder/'herdr-core'
    start = time.perf_counter()
    with trial.trial(core=core) as t:
        t0 = time.perf_counter()
        require(not t.gui()['errors'], 'startup')
        t1 = time.perf_counter()
        def space(name, argv):
            return t.call(app, 'do', 'space.new', json.dumps(dict(name=name, folder=str(t.root), argv=argv)))
        addr = space('Probe', ['/bin/sh','-c',BURST])['terminal']
        def ui():
            return next((q['status'] for s in t.call(app, 'ls')['spaces'] for tab in s['tabs']
                         for q in tab['terminals'] if q['terminal']==addr), None)
        wait_for(lambda: ui()=='working', 'working')
        space('Away', ['/bin/sh','-c','sleep 60'])
        begin = time.perf_counter()
        t.hc('send', addr, 'go')
        def complete():
            row = t.hc('get', addr)
            return row['turn']==128 and row['status']['state']=='done'
        wait_for(complete, '128 turns')
        wait_for(lambda: ui()=='done', 'unseen notification state')
        end = time.perf_counter()
        require(t.pid == t.verify()['pid'] and not t.call(app,'status')['errors'], 'runtime errors')
        cr, cc = sample(t.pid)
        ar, ac = sample(t.window.pid)
        return dict(core_start_ms=(t0-start)*1000, app_start_ms=(t1-t0)*1000,
                    burst_observed_ms=(end-begin)*1000, core_rss_kib=cr, app_rss_kib=ar,
                    core_cpu_s=cc, app_cpu_s=ac)


def main(reference):
    candidate = trial.BIN
    folders = dict(upstream=reference, hybrid=candidate)
    require(reference != candidate and reference.is_relative_to(trial.TMP), 'use scratch reference binaries')
    identity = {}
    for tag, folder in folders.items():
        identity[tag] = {}
        for fn in ['herdr-app', 'herdr-core']:
            path = folder/fn
            require(path.is_file() and not path.is_symlink(), 'expected separate binaries')
            identity[tag][fn] = dict(bytes=path.stat().st_size, sha256=hashlib.sha256(path.read_bytes()).hexdigest())
            symbols = subprocess.check_output(['nm','-gUj',path], text=True).splitlines()
            require(('_hr_step' in symbols)==(tag=='hybrid'), 'wrong binary pair')
    results = []
    for i in range(5):  # first pair warmup, then counterbalanced order
        for tag in (['upstream','hybrid'] if i%2==0 else ['hybrid','upstream']):
            row = run(folders[tag])
            if i:
                results.append(dict(pair=i,build=tag,**row))
    summary = {tag: {k:round(median(float(r[k]) for r in results if r['build']==tag),3) for k in row} for tag in folders}
    print(json.dumps(dict(binary=identity, medians=summary, samples=results), indent=2))


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())
