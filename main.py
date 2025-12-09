# job_scraper.py
import csv
import subprocess
from datetime import datetime
from airtest.core.api import *
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from poco.drivers.android.uiautomation import AndroidUiautomationPoco

from simpe_log import logger

import tkinter as tk
from tkinter import ttk, scrolledtext
import threading  # 用于避免 GUI 卡死
import sys
import pandas as pd
import matplotlib.pyplot as plt
import re

# 全局控制变量：用于通知爬取任务是否应停止
_stop_flag = False

# 设置中文字体（解决中文显示问题）
plt.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei']
plt.rcParams['axes.unicode_minus'] = False

def parse_salary(salary_str):
    salary_str = re.sub(r'·\d+薪', '', salary_str)
    range_match = re.search(r'(\d+)-(\d+)K', salary_str)
    if range_match:
        min_sal = int(range_match.group(1))
        max_sal = int(range_match.group(2))
        avg_sal = (min_sal + max_sal) / 2
        return min_sal, max_sal, avg_sal, 'K'
    single_match = re.search(r'(\d+)K', salary_str)
    if single_match:
        sal = int(single_match.group(1))
        return sal, sal, sal, 'K'
    return None, None, None, None


def generate_charts_and_return_fig():
    """
    读取今日CSV，生成图表，并返回第一个图表（直方图）的 Figure 对象
    同时保存全部三张图到本地
    """
    from datetime import datetime
    today = datetime.now().strftime("%Y-%m-%d")
    csv_file = f"{today}_jobs.csv"

    if not os.path.exists(csv_file):
        print(f"❌ 未找到今日数据文件: {csv_file}")
        return None

    try:
        df = pd.read_csv(csv_file)
        print(f"📊 读取数据完成，共 {len(df)} 条记录")

        # 解析薪资
        salary_parsed = df['salary'].apply(parse_salary)
        df[['min_salary', 'max_salary', 'avg_salary', 'salary_unit']] = pd.DataFrame(
            salary_parsed.tolist(), index=df.index
        )
        df_valid = df.dropna(subset=['avg_salary'])
        if df_valid.empty:
            print("❌ 无有效薪资数据")
            return None

        # === 生成直方图（用于GUI显示）===
        fig, ax = plt.subplots(figsize=(8, 5))
        colors = ['#2E86AB', '#A23B72', '#F18F01']

        n, bins, patches = ax.hist(df_valid['avg_salary'], bins=10, color=colors[0], alpha=0.7, edgecolor='white')
        mean_sal = df_valid['avg_salary'].mean()
        median_sal = df_valid['avg_salary'].median()
        ax.axvline(mean_sal, color=colors[1], linestyle='--', label=f'平均: {mean_sal:.1f}K')
        ax.axvline(median_sal, color=colors[2], linestyle='-.', label=f'中位数: {median_sal:.1f}K')

        ax.set_title('岗位薪资分布', fontsize=14, fontweight='bold')
        ax.set_xlabel('平均薪资 (K)')
        ax.set_ylabel('岗位数量')
        ax.legend(fontsize=10)
        ax.grid(True, alpha=0.3)

        plt.tight_layout()

        # === 保存其余图表（复用原逻辑简化版）===
        # 这里为了简洁，只展示核心保存逻辑；你可从 echart.py 复制完整函数
        def save_histogram():
            fig_full, ax_full = plt.subplots(figsize=(12, 8))
            ax_full.hist(df_valid['avg_salary'], bins=10, color='#2E86AB', alpha=0.7, edgecolor='white')
            ax_full.axvline(mean_sal, color='#A23B72', linestyle='--', linewidth=2, label=f'平均: {mean_sal:.1f}K')
            ax_full.axvline(median_sal, color='#F18F01', linestyle='-.', linewidth=2, label=f'中位数: {median_sal:.1f}K')
            ax_full.set_title('相关岗位薪资分布直方图', fontsize=18)
            ax_full.set_xlabel('平均薪资（K）')
            ax_full.set_ylabel('岗位数量')
            ax_full.legend()
            ax_full.grid(True, alpha=0.3)
            plt.tight_layout()
            plt.savefig('薪资分布直方图.png', dpi=300, bbox_inches='tight')
            plt.close(fig_full)

        def save_boxplot():
            fig2, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 8))
            ax1.boxplot(df_valid['avg_salary'], patch_artist=True, boxprops=dict(facecolor='#2E86AB'))
            ax1.set_title('平均薪资箱线图')
            ax1.set_ylabel('薪资 (K)')
            ax2.boxplot([df_valid['min_salary'], df_valid['max_salary']], labels=['最低', '最高'], patch_artist=True)
            ax2.set_title('薪资范围对比')
            ax2.set_ylabel('薪资 (K)')
            plt.tight_layout()
            plt.savefig('薪资范围箱线图.png', dpi=300, bbox_inches='tight')
            plt.close(fig2)

        def save_bar_chart():
            bins = [5, 8, 11, 14, 17, 20]
            labels = ['5-8K', '8-11K', '11-14K', '14-17K', '17-20K']
            df_valid['range'] = pd.cut(df_valid['avg_salary'], bins=bins, labels=labels, include_lowest=True)
            counts = df_valid['range'].value_counts().sort_index()
            fig3, ax3 = plt.subplots(figsize=(10, 6))
            bars = ax3.bar(counts.index, counts.values, color='#2E86AB')
            for bar in bars:
                ax3.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.1,
                         str(int(bar.get_height())), ha='center')
            ax3.set_title('各薪资区间岗位数量')
            ax3.set_xlabel('薪资区间')
            ax3.set_ylabel('岗位数量')
            plt.tight_layout()
            plt.savefig('各薪资区间岗位数量柱状图.png', dpi=300, bbox_inches='tight')
            plt.close(fig3)

        # 保存所有图表
        save_histogram()
        save_boxplot()
        save_bar_chart()
        print("✅ 所有图表已生成并保存")

        return fig  # 返回用于GUI显示的Figure

    except Exception as e:
        print(f"❌ 图表生成失败: {e}")
        return None



def run_in_thread(target, on_start=None, on_finish=None, *args, **kwargs):
    """
    在后台线程中运行目标函数，并支持开始/结束回调（用于控制 GUI 按钮状态）

    :param target: 要执行的函数
    :param on_start: 任务开始前调用的回调（如禁用按钮）
    :param on_finish: 任务结束后调用的回调（如启用按钮）
    :param args, kwargs: 传递给 target 的参数
    """

    def wrapper():
        if on_start:
            on_start()
        try:
            target(*args, **kwargs)
        except Exception as e:
            print(f"❌ 后台任务出错: {e}")
        finally:
            if on_finish:
                # 使用 root.after 确保在主线程更新 GUI
                import tkinter as tk
                root = tk._default_root  # 获取当前 Tk 实例（简单方案）
                if root:
                    root.after(0, on_finish)

    thread = threading.Thread(target=wrapper, daemon=True)
    thread.start()

def create_gui():
    """创建图形用户界面"""
    root = tk.Tk()
    root.title("Boss直聘岗位信息维护工具")
    root.geometry("600x500")

    # === 岗位数量输入 ===
    frame_input = ttk.Frame(root)
    frame_input.pack(pady=5)
    ttk.Label(frame_input, text="获取岗位数量:").pack(side=tk.LEFT)
    job_count_var = tk.StringVar(value="50")
    ttk.Entry(frame_input, textvariable=job_count_var, width=10).pack(side=tk.LEFT, padx=5)

    # === ADB 连接输入 ===
    frame_adb = ttk.Frame(root)
    frame_adb.pack(pady=5)
    ttk.Label(frame_adb, text="手机IP:端口:").pack(side=tk.LEFT)
    adb_address_var = tk.StringVar(value="192.168.0.104:37283")
    ttk.Entry(frame_adb, textvariable=adb_address_var, width=20).pack(side=tk.LEFT, padx=5)

    connect_btn = ttk.Button(frame_adb, text="连接手机", width=10)
    connect_btn.pack(side=tk.LEFT, padx=5)

    # === 日志显示区域 ===
    log_text = scrolledtext.ScrolledText(root, wrap=tk.WORD, height=22)
    log_text.pack(padx=10, pady=10, fill=tk.BOTH, expand=True)

    # === 图表显示区域（初始隐藏或空）===
    chart_frame = ttk.Frame(root, relief="groove", borderwidth=1)
    chart_frame.pack(padx=10, pady=5, fill=tk.BOTH, expand=True)
    chart_label = ttk.Label(chart_frame, text="点击“分析图表”查看可视化结果", foreground="gray")
    chart_label.pack(expand=True)

    canvas_widget = None  # 用于后续清除旧图表

    # === 控制按钮：开始 + 停止 ===
    button_frame = ttk.Frame(root)
    button_frame.pack(pady=5)

    start_btn = ttk.Button(button_frame, text="开始爬取", width=12)
    start_btn.pack(side=tk.LEFT, padx=5)

    stop_btn = ttk.Button(button_frame, text="停止", width=12, state='disabled')
    stop_btn.pack(side=tk.LEFT, padx=5)


    analyze_btn = ttk.Button(button_frame, text="分析图表", width=12)
    analyze_btn.pack(side=tk.LEFT, padx=5)

    # --- 后台任务函数（无任何 GUI 操作）---
    def connect_device(address):
        print(f"尝试连接设备: {address}...")
        adb_path = os.path.join(
            os.path.dirname(__file__),
            ".venv", "Lib", "site-packages",
            "airtest", "core", "android", "static", "adb", "windows", "adb.exe"
        )
        if not os.path.exists(adb_path):
            adb_path = "adb"

        result = subprocess.run(
            [adb_path, "connect", address],
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            timeout=10
        )
        output = (result.stdout or result.stderr).strip()
        if result.returncode == 0 and "connected" in output.lower():
            print(f"✅ 连接成功: {output}")
        else:
            print(f"❌ 连接失败: {output}")

    def start_scraping(num):
        scrape_jobs(num)  # 内部已有日志和停止检查

    # --- 按钮事件回调 ---
    def on_connect_click():
        addr = adb_address_var.get().strip()
        if not addr:
            print("❌ 请输入有效的 IP:端口")
            return
        connect_btn.config(state='disabled')
        run_in_thread(
            connect_device,
            on_finish=lambda: connect_btn.config(state='normal'),
            address=addr
        )

    def on_start_click():
        try:
            num = int(job_count_var.get())
            if num <= 0:
                raise ValueError
        except ValueError:
            print("❌ 请输入有效的正整数")
            return

        start_btn.config(state='disabled')
        stop_btn.config(state='normal')
        run_in_thread(
            start_scraping,
            on_finish=lambda: (
                start_btn.config(state='normal'),
                stop_btn.config(state='disabled')
            ),
            num=num
        )


    def on_stop_click():
        global _stop_flag
        _stop_flag = True
        stop_btn.config(state='disabled')
        print("🛑 正在请求停止...")


    def on_analyze_click():
        analyze_btn.config(state='disabled')
        print("🔍 正在生成分析图表...")

        def do_analyze():
            fig = generate_charts_and_return_fig()
            # 使用 root.after 确保在主线程更新 GUI
            root.after(0, lambda: finish_analyze(fig))

        def finish_analyze(fig):
            nonlocal canvas_widget
            # 清除旧图表
            if canvas_widget:
                canvas_widget.get_tk_widget().destroy()
                canvas_widget = None

            if fig is None:
                chart_label.config(text="❌ 图表生成失败，请检查数据文件")
            else:
                chart_label.pack_forget()  # 隐藏提示文字
                canvas = FigureCanvasTkAgg(fig, master=chart_frame)
                canvas.draw()
                canvas_widget = canvas  # 保存引用防止被回收
                canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

            analyze_btn.config(state='normal')

        run_in_thread(do_analyze, on_finish=lambda: None)


    # 绑定按钮命令
    connect_btn.config(command=on_connect_click)

    analyze_btn.config(command=on_analyze_click)


    start_btn.config(command=on_start_click)
    stop_btn.config(command=on_stop_click)

    # --- 重定向 print 到日志框 ---
    class PrintRedirector:
        def __init__(self, widget):
            self.widget = widget
        def write(self, msg):
            if msg.strip():
                self.widget.insert(tk.END, msg)
                self.widget.insert(tk.END, "\n")
                self.widget.see(tk.END)
        def flush(self):
            pass

    sys.stdout = PrintRedirector(log_text)

    return root

def create_poco():
    """初始化Poco"""
    auto_setup(__file__)
    return AndroidUiautomationPoco(use_airtest_input=True, screenshot_each_action=False)


def parse_job_page(poco, is_screenshot=False):
    """解析工作详情页并截图"""
    try:
        # 获取岗位信息
        job_name = poco("com.hpbr.bosszhipin:id/tv_job_name").get_text()
        job_salary = poco("com.hpbr.bosszhipin:id/tv_job_salary").get_text()
        location = poco("com.hpbr.bosszhipin:id/tv_required_location").get_text()
        boss_name = poco("com.hpbr.bosszhipin:id/tv_boss_name").get_text()
        description = poco("com.hpbr.bosszhipin:id/tv_description").attr('text') if \
            poco("com.hpbr.bosszhipin:id/tv_description").exists() else "暂无描述"

        # 截图并保存
        # timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        # screenshot_filename = f"screenshot/screenshot_{timestamp}.png"
        # snapshot(screenshot_filename)

        # 记录时间和日志
        log_timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        logger.info(log_timestamp + " " + "".join([job_name, job_salary, location, boss_name, description]))

        return {
            'job_name': job_name,
            'salary': job_salary,
            'location': location,
            'boss_name': boss_name,
            'description': description,
            # 'screenshot': screenshot_filename
        }
    except Exception as e:
        print(f"解析页面失败: {e}")
        return None


# 更新 save_to_csv 函数以包含截图列
def save_to_csv(data):
    """保存数据到CSV文件"""
    # 获取当前日期
    current_date = datetime.now().strftime("%Y-%m-%d")
    filename = f"{current_date}_jobs.csv"

    # 检查文件是否存在
    file_exists = False
    try:
        with open(filename, 'r', encoding='utf-8'):
            file_exists = True
    except FileNotFoundError:
        pass

    # 写入数据
    with open(filename, 'a', newline='', encoding='utf-8') as csvfile:
        fieldnames = ['job_name', 'salary', 'location', 'boss_name', 'description', 'screenshot']
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)

        # 如果文件不存在，写入表头
        if not file_exists:
            writer.writeheader()

        # 写入数据行
        writer.writerow(data)

    print(f"数据已保存到 {filename}")


def swipe_to_next(poco):
    """滑动到下一个岗位"""
    try:
        tv_job_name = poco("com.hpbr.bosszhipin:id/tv_job_name")
        tv_job_name.swipe([-0.9, -0.1], duration=0.1)
        time.sleep(0.3)
    except Exception as e:
        print(f"滑动失败: {e}")


def scrape_jobs(num_jobs=10):
    """爬取指定数量的岗位数据（支持中途停止）"""
    global _stop_flag
    _stop_flag = False  # 每次开始前重置

    poco = create_poco()
    start_app("com.hpbr.bosszhipin")

    for i in range(num_jobs):
        if _stop_flag:
            print("🛑 用户已停止爬取")
            return

        print(f"正在爬取第 {i + 1} 个岗位...")

        job_data = parse_job_page(poco)
        if job_data:
            save_to_csv(job_data)
            print(f"已爬取岗位: {job_data['job_name']}")
        else:
            print("未能获取岗位信息")

        swipe_to_next(poco)

    print("✅ 爬取完成！")


if __name__ == "__main__":
    # 启动图形界面
    app = create_gui()
    app.mainloop()
    # pyinstaller --noconfirm --onefile --windowed  --name "JobPioneer" "main.py"
