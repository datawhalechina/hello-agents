import os
import subprocess
import sys
def run_sim_script(script_path, timeout=15):
    """运行指定的 Python 仿真脚本，返回退出码和输出日志"""
    if not os.path.isfile(script_path):
        return f"执行失败：找不到脚本 {script_path}"

    try:
        proc = subprocess.run(
            [sys.executable, "-X", "utf8", script_path],
            capture_output=True,   # 把原本要打在屏幕上的字拦截下来，存进 proc
            text=True,             # 拦下来的内容直接转成普通字符串（不是字节码）
            encoding="utf-8",      # 按 UTF-8 解码中文
            errors="replace",      # 遇到实在解不出来的乱码字节就用问号顶替，别崩溃
            timeout=timeout,       # 最多等 15 秒
        )
    except subprocess.TimeoutExpired:
        return f"执行超时：脚本超过 {timeout} 秒未结束。"

    stdout = proc.stdout.strip()[-1500:]
    stderr = proc.stderr.strip()[-1500:]
    return (
        f"退出码: {proc.returncode}\n"
        f"--- STDOUT ---\n{stdout}\n"
        f"--- STDERR ---\n{stderr}"
    )