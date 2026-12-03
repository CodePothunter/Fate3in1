#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Part of Fate3in1. Copyright (C) 2026 Fate3in1 contributors.
# SPDX-License-Identifier: AGPL-3.0-only
"""一键安装运行环境。

  python setup.py                    # 新建 <skill>/.venv（吠陀依赖 + lunar_python）并安装 iztro
  python setup.py --reuse-venv PATH  # 复用已有的 vedic-calculator venv（软链为 <skill>/.venv，补装 lunar_python）
  python setup.py --skip-node        # 只装 Python 部分

Python 部分委托给 vendored 上游 setup_env.py（处理 PyJHora 隐藏依赖与星历），再补装 lunar_python。
需要 Python 3.8–3.13、Node.js >= 18、约 600 MB 磁盘。
"""
import argparse
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
VENV = os.path.join(SKILL, ".venv")
UPSTREAM_SETUP = os.path.join(SKILL, "vendor", "vedic-calculator", "scripts", "setup_env.py")
ZIWEI = os.path.join(SKILL, "engine", "ziwei")


def run(cmd, **kw):
    print("$ " + " ".join(cmd))
    return subprocess.run(cmd, **kw).returncode


def venv_py(path):
    for rel in (("bin", "python"), ("Scripts", "python.exe")):
        p = os.path.join(path, *rel)
        if os.path.isfile(p):
            return p
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--reuse-venv", default=None)
    ap.add_argument("--skip-node", action="store_true")
    a = ap.parse_args()

    if a.reuse_venv:
        src = os.path.abspath(a.reuse_venv)
        if not venv_py(src):
            sys.exit("不是有效的 venv：%s" % src)
        if os.path.lexists(VENV):
            sys.exit("%s 已存在；如需改为复用，先手动移除它" % VENV)
        os.symlink(src, VENV)
        print("已软链 %s → %s" % (VENV, src))
    elif not venv_py(VENV):
        if run([sys.executable, "-I", UPSTREAM_SETUP, "--target", VENV]) != 0:
            sys.exit("上游 setup_env.py 失败（常见：磁盘不足 / Python 3.14 / 网络）。修复后重跑。")
    py = venv_py(VENV)
    if run([py, "-m", "pip", "install", "-q", "lunar_python>=1.4.9"]) != 0:
        sys.exit("安装 lunar_python 失败")

    if not a.skip_node:
        node, npm = shutil.which("node"), shutil.which("npm")
        if not node or not npm:
            sys.exit("未找到 node/npm（需要 Node.js >= 18）。装好后重跑，或加 --skip-node。")
        cmd = [npm, "ci", "--no-audit", "--no-fund"] if os.path.isfile(
            os.path.join(ZIWEI, "package-lock.json")) else [npm, "install", "--no-audit", "--no-fund"]
        if run(cmd, cwd=ZIWEI) != 0:
            sys.exit("iztro 安装失败")

    print("\n安装完成。验证：python %s" % os.path.join(HERE, "doctor.py"))


if __name__ == "__main__":
    main()
