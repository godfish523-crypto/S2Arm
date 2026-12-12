#!/usr/bin/env python3
# 门禁覆盖：pack/onphone/inproc.py tests/onphone_inproc_win_test.py
# 电脑出 iOS 包在 Windows 上组装预编壳时，ship_ext 经 inproc.run_py 进程内跑 embed.py，进出各过一次 peak()（读本进程内存峰值）。
#   Windows 的 ctypes.CDLL 必须给库名，CDLL(None) 抛 TypeError；12-11 这个异常抛穿，整单「预编壳组装失败」。
# 本测在子进程里把 ctypes.CDLL 换成 Windows 的行为（name 为 None 就抛 TypeError，与 CPython Lib/ctypes/__init__.py 在 Windows 上同一句），
#   再走一遍 inproc 里所有读本进程符号的入口：期望都不抛，读数类返回「拿不到」（None / (None, None)），peak() 不记峰值。
# 负对照见提交说明（改前 inproc.py 在同一子进程里抛 TypeError）。
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROBE = r'''
import ctypes, os, sys
real = ctypes.CDLL
class WinCDLL(real):
    def __init__(self, name, *a, **k):
        if '/' in name or '\\' in name:   # Windows 上 name=None 在这一句抛 TypeError
            pass
        real.__init__(self, name, *a, **k)
ctypes.CDLL = WinCDLL
sys.path.insert(0, os.path.join(sys.argv[1], 'pack', 'onphone'))
import inproc
inproc.mark('探针')
with inproc.peak('embed.py'):
    pass
print('footprint', inproc.footprint_mb())
print('relief', inproc._malloc_relief())
print('peaks', len(inproc.PEAKS))
'''

r = subprocess.run([sys.executable, '-I', '-c', PROBE, ROOT], capture_output=True, text=True)
out = r.stdout.split('\n')
bad = []
if r.returncode != 0:
    bad.append(f'子进程退出 {r.returncode}：{r.stderr.strip().splitlines()[-1:] }')
for want in ('footprint None', 'relief (None, None)', 'peaks 0'):
    if want not in out:
        bad.append(f'期望「{want}」，读到 {out}')
for b in bad:
    print('✗', b)
print(('✗' if bad else '✓') + ' onphone_inproc_win：Windows 上（CDLL(None) 抛 TypeError）inproc 的进程符号读取全部按拿不到处理')
sys.exit(1 if bad else 0)
