import os
import shutil
import glob
import sys

# Windows 下设置标准输出为 UTF-8
sys.stdout.reconfigure(encoding='utf-8')

base_dir = r"d:\香蕉说书人\说书人生产线"
input_dir = os.path.join(base_dir, "input")
temp_dir = os.path.join(base_dir, "temp")
output_dir = os.path.join(base_dir, "output", "成品有声书")

print("开始清理工作...")

# 1. 查找 output 目录下的所有 txt 文件，移动回 input 目录
txt_files = glob.glob(os.path.join(output_dir, "**", "*.txt"), recursive=True)
if txt_files:
    print(f"找到 {len(txt_files)} 个已归档的 txt 文件，正在移回 input 目录...")
    for f in txt_files:
        # 只移动原本的小说 txt (排除可能是其他名字的 txt, 比如 _script.txt 这种中间产物)
        if not f.endswith("_script.txt"):
            try:
                shutil.move(f, os.path.join(input_dir, os.path.basename(f)))
                print(f"  - 移回: {os.path.basename(f)}")
            except Exception as e:
                print(f"  移动失败: {f}, 错误: {e}")

# 2. 清空 temp 缓存目录
if os.path.exists(temp_dir):
    print("正在清空 temp 缓存目录...")
    try:
        shutil.rmtree(temp_dir)
        os.makedirs(temp_dir, exist_ok=True)
        print("  temp 目录已清空")
    except Exception as e:
        print(f"  清空 temp 失败: {e}")

# 3. 删除刚才出错的那次输出文件夹 (或者全部清空)
if os.path.exists(output_dir):
    print("正在清空 output/成品有声书 目录，以便重新生成干净且排序正确的文件...")
    try:
        shutil.rmtree(output_dir)
        os.makedirs(output_dir, exist_ok=True)
        print("  output/成品有声书 目录已清空")
    except Exception as e:
        print(f"  清空 output 失败: {e}")

print("清理完成！你可以重新运行 python main.py 了。")
