"""Plot archived mixed-load runs in collection order using the report calculations."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from verify import ROOT, read_run


def main():
    labels, ttft, goodput, colors = [], [], [], []
    for budget, color in ((512, "#087F79"), (1024, "#465D9B")):
        for repeat in range(1, 4):
            _, rate, peak, summary = read_run(budget, repeat)
            labels.append(f"{budget:>4}   R{repeat}     {rate:.2f}      {peak:2}")
            ttft.append(summary["groups"]["short"]["ttft"]["p95_ms"])
            goodput.append(summary["goodput_requests_per_s"])
            colors.append(color)

    fig, axes = plt.subplots(1, 2, figsize=(11.6, 3.95))
    fig.subplots_adjust(left=.29, right=.965, top=.79, bottom=.16, wspace=.18)
    ink = "#192D44"
    positions = [0, 1, 2, 3.4, 4.4, 5.4]
    panels = [
        ("Short requests · P95 TTFT (ms)", ttft, 2900, [0, 1000, 2000], "%.0f"),
        ("All requests · Goodput (req/s)", goodput, 9.6, [0, 2, 4, 6, 8], "%.2f"),
    ]
    for ax, (title, values, limit, ticks, fmt) in zip(axes, panels):
        bars = ax.barh(positions, values, color=colors, height=.56)
        ax.bar_label(bars, fmt=fmt, padding=5, color=ink, fontsize=10)
        ax.set(xlim=(0, limit), ylim=(6, -.6), xticks=ticks, yticks=[])
        ax.spines[:].set_visible(False)
        ax.set_title(title, loc="left", fontsize=12, color=ink, weight="bold", pad=14)
        ax.tick_params(length=0, labelcolor="#58687C")
        ax.set_axisbelow(True)
        ax.grid(axis="x", color="#E2E9EF")
        ax.axhline(2.7, color="#D8E1E9", lw=.9)
    axes[0].set_yticks(positions, labels, fontfamily="monospace", fontsize=10.5)
    axes[0].tick_params(axis="y", pad=18, labelcolor=ink)
    for x, label in zip((-.66, -.51, -.32, -.1), ("Budget", "Run", "Req/s", "Peak")):
        axes[0].text(x, 1.069, label, ha="center", transform=axes[0].transAxes,
                     fontsize=10, weight="bold", color=ink)
    fig.text(.033, .035, "Req/s = observed starts per second     ·     Peak = max in-flight requests     ·     Target = 8 req/s     ·     200 requests per run",
             fontsize=10, color="#43546B")
    fig.savefig(ROOT / "mixed-load.png", dpi=160, bbox_inches="tight", pad_inches=.18)
    plt.close(fig)


if __name__ == "__main__":
    main()
