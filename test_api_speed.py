import requests
import time
import matplotlib.pyplot as plt
import numpy as np
import matplotlib.pyplot as plt

plt.rcParams["font.sans-serif"] = ["Microsoft JhengHei"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["font.size"] = 12

url = "http://127.0.0.1:8000/api/cpp"

data = {
    "board": ".....u...B..R.u...B.uu.......R......",
    "enemyblue": 2,
    "max_move": 13
}

N = 100


api_times = []
cpp_times = []
overheads = []

session = requests.Session()

for i in range(N):

    start = time.perf_counter()

    response = session.post(url, json=data, timeout=15)

    api_time = (time.perf_counter() - start) * 1000

    response.raise_for_status()

    cpp_time = float(response.headers["X-CPP-Time"])
    overhead = api_time - cpp_time

    api_times.append(api_time)
    cpp_times.append(cpp_time)
    overheads.append(overhead)

    print(
        f"[{i+1}/{N}] "
        f"API: {api_time:.2f} ms | "
        f"CPP: {cpp_time:.2f} ms | "
        f"Overhead: {overhead:.2f} ms"
    )

# 統計數據
for name, values in [
    ("API", api_times),
    ("CPP", cpp_times),
    ("Overhead", overheads)
]:
    print(f"\n--- {name} ---")
    print(f"Average: {np.mean(values):.2f} ms")
    print(f"Min:     {np.min(values):.2f} ms")
    print(f"Max:     {np.max(values):.2f} ms")
    print(f"P95:     {np.percentile(values, 95):.2f} ms")
    print(f"P99:     {np.percentile(values, 99):.2f} ms")

# 畫圖
x = range(1, N + 1)

fig, ax = plt.subplots(3, 1, figsize=(12, 12))

fig.suptitle(
    "FastAPI 與 C++ 求解器效能分析",
    fontsize=20,
    fontweight="bold"
)

# 第一張：API 與 C++ 執行時間比較
ax[0].plot(
    x, api_times,
    label=f"API 總耗時（平均 {np.mean(api_times):.2f} ms）",
    color="royalblue"
)

ax[0].plot(
    x, cpp_times,
    label=f"C++ 求解器（平均 {np.mean(cpp_times):.2f} ms）",
    color="darkorange"
)

ax[0].set_title("API 與 C++ 執行時間比較")
ax[0].set_xlabel("請求次數")
ax[0].set_ylabel("執行時間（毫秒）")
ax[0].legend()
ax[0].grid(alpha=0.3)

# 第二張：API 額外耗時
ax[1].plot(
    x, overheads,
    color="seagreen",
    label="額外耗時"
)

ax[1].axhline(
    np.mean(overheads),
    color="red",
    linestyle="--",
    label=f"平均耗時：{np.mean(overheads):.2f} ms"
)

ax[1].set_title("API 額外耗時（總耗時扣除 C++ 執行時間）")
ax[1].set_xlabel("請求次數")
ax[1].set_ylabel("耗時（毫秒）")
ax[1].legend()
ax[1].grid(alpha=0.3)

# 第三張：API 回應時間分布
ax[2].hist(
    api_times,
    bins=20,
    color="royalblue",
    edgecolor="white",
    alpha=0.8,
    label="請求數量"
)

ax[2].axvline(
    np.mean(api_times),
    color="green",
    linestyle="--",
    label=f"平均值：{np.mean(api_times):.2f} ms"
)

ax[2].axvline(
    np.percentile(api_times, 95),
    color="red",
    linestyle="--",
    label=f"第 95 百分位數：{np.percentile(api_times, 95):.2f} ms"
)

ax[2].set_title("API 回應時間分布")
ax[2].set_xlabel("回應時間（毫秒）")
ax[2].set_ylabel("請求數量（次）")
ax[2].legend()
ax[2].grid(alpha=0.3)

# 自動排版
plt.tight_layout()

# 儲存高解析度圖片
plt.savefig(
    "API效能分析.png",
    dpi=300,
    bbox_inches="tight"
)

plt.show()