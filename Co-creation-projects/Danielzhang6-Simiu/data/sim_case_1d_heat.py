# 1D 瞬态热传导显式差分（故意埋入数值不稳定 Bug）
alpha = 1e-4  # 热扩散率 (m^2/s)
dx = 0.01     # 空间步长 (m)
dt = 0.6      # 时间步长 (s) -> r = 0.6 > 0.5，违反稳定性条件
nx = 21
nt = 100

T = [300.0] * nx
T[0] = 500.0   # 左端高温边界
T[-1] = 300.0  # 右端低温边界

r = alpha * dt / (dx ** 2)
print(f"参数: dx={dx}, dt={dt}, r={r:.3f}")

for _ in range(nt):
    T_new = T.copy()
    for i in range(1, nx - 1):
        T_new[i] = T[i] + r * (T[i + 1] - 2 * T[i] + T[i - 1])
    T = T_new

print(f"计算完成，最终温度范围: min={min(T):.2e} K, max={max(T):.2e} K")