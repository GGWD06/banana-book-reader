"""
🔍 环境检查脚本
验证所有依赖是否就绪：GPT-SoVITS API连接、ffmpeg等
"""

import os
import sys
import shutil
import subprocess


def check_python_version():
    """检查Python版本"""
    v = sys.version_info
    print(f"  Python: {v.major}.{v.minor}.{v.micro}", end="")
    if v.major == 3 and v.minor >= 9:
        print(" ✅")
        return True
    else:
        print(" ❌ (需要 Python 3.9+)")
        return False


def check_pip_package(package_name: str, import_name: str = None) -> bool:
    """检查Python包是否已安装"""
    if import_name is None:
        import_name = package_name

    try:
        __import__(import_name)
        print(f"  {package_name}: 已安装 ✅")
        return True
    except ImportError:
        print(f"  {package_name}: 未安装 ❌")
        return False

def check_gptsovits_api(api_url: str = "http://127.0.0.1:9880") -> bool:
    """检查 GPT-SoVITS API 是否正常运行"""
    try:
        import requests
        # GPT-SoVITS TTS API 默认端口通常是 9880，我们这里随便发一个空请求看看通不通
        # 有些API可能 / 返回 404，但只要能连上说明服务是活的
        try:
            res = requests.get(api_url, timeout=2)
            print(f"  GPT-SoVITS API ({api_url}): 连通成功 ✅")
            return True
        except requests.exceptions.RequestException:
            print(f"  GPT-SoVITS API ({api_url}): 连接失败 ⚠️")
            print(f"    → 请确保您已在 GPT-SoVITS 整合包中开启了 API 服务")
            return False
    except ImportError:
        print(f"  GPT-SoVITS API ({api_url}): 无法检查 (缺少 requests 包) ⚠️")
        return False


def check_ffmpeg() -> bool:
    """检查ffmpeg是否在PATH中"""
    ffmpeg_path = shutil.which("ffmpeg")
    if ffmpeg_path:
        print(f"  ffmpeg: {ffmpeg_path} ✅")
        return True
    else:
        print(f"  ffmpeg: 未找到 ❌")
        print(f"    → Windows: 从 https://ffmpeg.org 下载，将bin目录加入系统PATH")
        print(f"    → 或运行: winget install ffmpeg")
        return False


def check_gpu():
    """检查GPU状态"""
    try:
        import torch
        if torch.cuda.is_available():
            gpu_name = torch.cuda.get_device_name(0)
            vram = torch.cuda.get_device_properties(0).total_memory / (1024**3)
            print(f"  GPU: {gpu_name} ({vram:.1f}GB) ✅")
            return True
        else:
            print(f"  GPU: CUDA不可用 ⚠️（将使用CPU，速度较慢）")
            return False
    except ImportError:
        print(f"  GPU: PyTorch未安装 ⚠️")
        return False


def main():
    print("=" * 50)
    print("🔍 说书人生产线 - 环境检查")
    print("=" * 50)

    all_ok = True

    # 1. Python版本
    print("\n📋 基础环境:")
    all_ok &= check_python_version()


    # 3. Python依赖包
    print("\n📦 Python依赖:")
    packages = [
        ("requests", "requests"),
        ("soundfile", "soundfile"),
        ("pydub", "pydub"),
        ("pydantic", "pydantic"),
        ("tqdm", "tqdm"),
        ("pyyaml", "yaml"),
    ]
    for pkg_name, import_name in packages:
        all_ok &= check_pip_package(pkg_name, import_name)

    # 4. ffmpeg
    print("\n🎵 音频工具:")
    all_ok &= check_ffmpeg()

    # 5. GPT-SoVITS API 服务
    print("\n🌐 GPT-SoVITS 服务:")
    import yaml
    try:
        with open("config.yaml", "r", encoding="utf-8") as f:
            config = yaml.safe_load(f)
            api_url = config.get("tts", {}).get("api_url", "http://127.0.0.1:9880")
    except:
        api_url = "http://127.0.0.1:9880"
    check_gptsovits_api(api_url)  # 只做检查提醒，不是启动硬性要求

    # 6. GPU
    print("\n🖥️ GPU加速:")
    check_gpu()  # GPU不是硬性要求

    # 6. 目录结构
    print("\n📂 项目目录:")
    for d in ["input", "temp", "output"]:
        if os.path.isdir(d):
            print(f"  {d}/: 存在 ✅")
        else:
            print(f"  {d}/: 不存在（将自动创建）")

    # 总结
    print(f"\n{'='*50}")
    if all_ok:
        print("✅ 所有检查通过！可以运行 python main.py")
    else:
        print("❌ 有依赖未就绪，请按上方提示安装后重试")
        print("\n快速安装命令:")
        print("  pip install requests soundfile pydub pydantic tqdm pyyaml")
    print("=" * 50)


if __name__ == "__main__":
    main()
