"""Plot validated summaries; labels reflect the actual sample count."""
import argparse
import csv
from pathlib import Path
import matplotlib
# 使用不需要图形窗口的后端，方便在无桌面环境生成图片；要在导入 pyplot 前设置。
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]

def plot_load_reports(report_dir, output_dir):
    # fig 是整张图，axes 是 2×2 子图数组；axes[row, 0] 选某行的吞吐图。
    fig, axes = plt.subplots(2, 2, figsize=(11.5, 8))
    for row, section, labels in ((0, "baseline", ["1 req/s, C1", "Unlimited rate, C1"]),
                                (1, "concurrency", ["C32", "C64", "C128"])):
        with (report_dir / f"{section}-summary.csv").open(encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        x = list(range(len(rows)))
        # CSV 字段都是文本，显式转数值；吞吐图使用轮均值和轮间 SD，不是合并吞吐。
        means = [float(r["throughput_run_mean"]) for r in rows]
        deviations = [float(r["throughput_run_sd"]) for r in rows]
        bars = axes[row,0].bar(x, means, yerr=deviations, capsize=5, color="#237f8c", width=.55)
        axes[row,0].bar_label(bars, fmt="%.1f", padding=6)
        axes[row,0].set_ylim(0, max(a+b for a,b in zip(means,deviations))*1.25)
        axes[row,0].set_ylabel("Output tokens/s (run mean +/- SD)")
        # 报表是毫秒、图标签是秒，此处除以 1000 保持单位一致。
        latencies=[float(r["p95_e2el_ms"])/1000 for r in rows]
        bars=axes[row,1].bar(x,latencies,color="#cf8651",width=.55)
        axes[row,1].bar_label(bars,fmt="%.2f",padding=5)
        axes[row,1].set_ylim(0,max(latencies)*1.25)
        axes[row,1].set_ylabel("Pooled P95 E2EL (seconds)")
        for ax in axes[row]:
            ax.set_xticks(x,labels)
            ax.set_title("Baseline: 3 x 200 requests/condition" if row==0 else
                         "Concurrency: 3 x 512 requests/condition (7-15 s/run)",fontsize=10)
            ax.spines[["top","right"]].set_visible(False)
            ax.grid(axis="y",alpha=.15);ax.set_axisbelow(True)
    fig.suptitle("Single-GPU inference: baseline and finite-batch concurrency",fontsize=14)
    fig.text(.5,.014,"159-161 input / 64 output tokens | APC OFF | E2EL excludes client queue | SD is not a confidence interval",
             ha="center",fontsize=9)
    fig.tight_layout(rect=(0,.04,1,.96))
    fig.savefig(output_dir/"load-overview.png",dpi=170)
    # 保存后关闭图对象，释放绘图资源；关闭不会删除已保存的图片。
    plt.close(fig)
    print(output_dir/"load-overview.png")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summary", type=Path, default=ROOT / "reports/prefix-cache-summary.csv")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "reports/figures")
    parser.add_argument("--load-report-dir", type=Path, help="Optional baseline/concurrency summaries directory")
    args = parser.parse_args()
    with args.summary.open(encoding="utf-8") as f:
        # 以组名建立索引，后面可直接查 shared_off 等键，而无需反复扫描 CSV。
        data = {r["group"]: r for r in csv.DictReader(f)}
    args.output_dir.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.8))
    # zip 同步拿到子图、输入类型、标题；三个固定序列按位置对应。
    for ax, prefix, title in zip(axes, ("shared", "independent_cold"), ("Shared prefix (prewarmed)", "Independent prefixes (cold start)")):
        rows = [data[prefix + "_" + mode] for mode in ("off", "on")]
        bars = ax.bar([0, 1], [float(r["mean_all"]) for r in rows],
                      yerr=[float(r["run_std"]) for r in rows], capsize=5,
                      color=["#63758a", "#168d89"], width=.58)
        ax.bar_label(bars, fmt="%.2f", padding=7)
        ax.set_xticks([0, 1], ["APC OFF", "APC ON"])
        ax.set(title=title, ylabel="Mean TTFT (ms)", ylim=(0, 130))
        ax.set_ylim(0, max(float(r["mean_all"])+float(r["run_std"]) for r in rows) * 1.25)
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", alpha=.15)
        ax.set_axisbelow(True)
        counts = " / ".join(f"{mode}: {r['runs']} runs, {r['requests']} requests" for mode, r in zip(("OFF", "ON"), rows))
        ax.set_xlabel(counts, fontsize=9, labelpad=12)
    fig.suptitle("vLLM prefix caching: all measured requests retained", fontsize=14)
    fig.text(.5, .015, "Error bars: sample standard deviation of run means (not confidence intervals)", ha="center", fontsize=9)
    fig.tight_layout(rect=(0, .04, 1, .96))
    fig.savefig(args.output_dir / "prefix-cache-ttft.png", dpi=180)
    # 保存后关闭图对象，释放绘图资源；关闭不会删除已保存的图片。
    plt.close(fig)
    print(args.output_dir / "prefix-cache-ttft.png")
    # or 返回第一个真值对象：用户没指定目录（None）时回退到 APC 汇总所在目录。
    load_dir = args.load_report_dir or args.summary.parent
    if all((load_dir / f"{name}-summary.csv").exists() for name in ("baseline", "concurrency")):
        plot_load_reports(load_dir, args.output_dir)

if __name__ == "__main__":
    main()
