#!/usr/bin/env python3
# 门禁手动：需要 Vulkan 容器（android/tests/vk/run.sh --land-readback，DQ=1）
"""DQ 录制线程执行 begin / reset 的负对照：
把 OP_DQ_BEGIN_CMD 或 OP_DQ_RESET_POOL 在录制线程里吞掉，DQ=1 的 land-readback 必须红；
跑完一定还原源码。
用法：python3 android/tests/vk/dq_reset_cmdpool_mutation_test.py
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
INC = ROOT / 'android/native/nvn/nvn_vk_dq.inc'
RUN = ROOT / 'android/tests/vk/run.sh'
BEGIN = '''    case OP_DQ_BEGIN_CMD: { const a_dq_begin *a = (const void *)p; VkCommandBufferBeginInfo bi; memset(&bi, 0, sizeof bi); bi.sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO; bi.flags = a->flags;
        VkResult rr = vkBeginCommandBuffer(a->cb, &bi); if (rr != VK_SUCCESS) __atomic_store_n(&g_dq_fatal, (int)rr, __ATOMIC_RELEASE); break; }'''
RESET = '''    case OP_DQ_RESET_POOL: { const a_dq_pool *a = (const void *)p; VkResult rr = vkResetCommandPool(a->dev, a->pool, a->flags); if (rr != VK_SUCCESS) __atomic_store_n(&g_dq_fatal, (int)rr, __ATOMIC_RELEASE); break; }'''
MUTATIONS = [
    ('吞掉 begin', BEGIN, '    case OP_DQ_BEGIN_CMD: { (void)p; break; }   // 变异：不执行 begin'),
    ('吞掉 reset', RESET, '    case OP_DQ_RESET_POOL: { (void)p; break; }   // 变异：不执行 reset'),
]


def run():
    return subprocess.run(['bash', str(RUN), '--land-readback'], cwd=ROOT, capture_output=True, text=True,
                          timeout=300, env={**os.environ, 'S2A_TEST_NVK_DQ': '1'})


def main():
    src = INC.read_text(encoding='utf-8')
    try:
        pos = run()
        if pos.returncode != 0 or 'LAND_READBACK valid and invalidated paths: failures=0' not in (pos.stdout + pos.stderr):
            sys.exit('正对照没过\n' + (pos.stdout + pos.stderr)[-1200:])
        print('正对照：绿', flush=True)
        print('【负对照开始】', flush=True)
        for name, old, new in MUTATIONS:
            assert src.count(old) == 1, (name, '变异锚点必须恰好出现一次')
            INC.write_text(src.replace(old, new), encoding='utf-8')
            try:
                r = run()
            finally:
                INC.write_text(src, encoding='utf-8')
            out = r.stdout + r.stderr
            if r.returncode == 0:
                sys.exit(name + '：变异体居然通过了')
            print('  %s：已拦住（land-readback / VVL 红）' % name, flush=True)
        print('【负对照结束】', flush=True)
    finally:
        INC.write_text(src, encoding='utf-8')
    print('PASS: DQ begin / reset 共 %d 个变异体被单测拦住' % len(MUTATIONS))


main()
