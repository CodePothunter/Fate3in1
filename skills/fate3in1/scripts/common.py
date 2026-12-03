# -*- coding: utf-8 -*-
# Part of Fate3in1. Copyright (C) 2026 Fate3in1 contributors.
# SPDX-License-Identifier: AGPL-3.0-only
"""Shared paths, hard-fail helper and small utilities.

设计原则：排盘静默出错是本技能最坏的失败模式——一个经度/时区错，三套盘全错，
而产物看起来完全正常。所以依赖缺失、输入不合法一律硬失败（退出码 2），不生成残缺盘。
"""
import json
import os
import shutil
import subprocess
import sys

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(SCRIPTS_DIR)
ZIWEI_DIR = os.path.join(SKILL_DIR, "engine", "ziwei")
ZIWEI_JS = os.path.join(ZIWEI_DIR, "ziwei_chart.js")
VEDIC_DIR = os.path.join(SKILL_DIR, "vendor", "vedic-calculator", "scripts")
VENV_DIR = os.environ.get("FATE3IN1_VENV") or os.path.join(SKILL_DIR, ".venv")


class ChartError(Exception):
    """Raised for any condition under which a chart must NOT be produced."""


def die(msg, code=2, doctor_hint=True):
    hint = ("  先跑依赖体检：python %s\n" % os.path.join(SCRIPTS_DIR, "doctor.py")) if doctor_hint else ""
    sys.stderr.write("\n[fate3in1] 错误：%s\n%s\n" % (msg, hint))
    raise SystemExit(code)


def venv_python():
    """Interpreter of the skill venv (holds pysweph/PyJHora/lunar_python)."""
    for rel in (("bin", "python"), ("Scripts", "python.exe")):
        p = os.path.join(VENV_DIR, *rel)
        if os.path.isfile(p):
            return p
    return None


def ensure_venv():
    """Re-exec the current script inside the skill venv if we are not already there."""
    py = venv_python()
    if py is None:
        die("找不到技能 venv（%s）。运行：python %s"
            % (VENV_DIR, os.path.join(SCRIPTS_DIR, "setup.py")))
    if os.path.realpath(sys.prefix) != os.path.realpath(VENV_DIR):
        os.execv(py, [py] + sys.argv)


def node_bin():
    return shutil.which("node")


def run_node(script, payload, timeout=60):
    node = node_bin()
    if not node:
        raise ChartError("未找到 node（需要 Node.js >= 18）")
    proc = subprocess.run([node, script, json.dumps(payload, ensure_ascii=False)],
                          capture_output=True, text=True, timeout=timeout)
    if proc.returncode != 0:
        raise ChartError("%s 失败：%s" % (os.path.basename(script), proc.stderr.strip()))
    try:
        return json.loads(proc.stdout)
    except ValueError as e:
        raise ChartError("%s 输出不是 JSON：%s" % (os.path.basename(script), e))


def write_text(path, text):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def write_json(path, obj):
    write_text(path, json.dumps(obj, ensure_ascii=False, indent=2, default=str))


def read_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)
