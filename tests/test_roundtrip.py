"""Round-trip 冒烟测试：embed → extract 在无攻击下应完全恢复。

这是整个复现的第一道也是最硬的一道检验：如果嵌入和解码两端有任何一处
不一致（DCT 归一化、频段切法、Γ 构造、QIM 标记），BER 立刻暴露问题。

运行（在项目根目录）：
    python -m tests.test_roundtrip
"""
import numpy as np

from core.embed import embed
from core.extract import extract
from config import PARAMS


def snr_db(clean, noisy):
    """信噪比（不可感知性指标，论文要求 > 20 dB）。"""
    p_sig = np.sum(clean ** 2)
    p_noise = np.sum((noisy - clean) ** 2)
    return 10 * np.log10(p_sig / p_noise)


def ber(bits_a, bits_b):
    """比特错误率（鲁棒性指标，论文要求 <= 20%）。"""
    return float(np.mean(np.asarray(bits_a) != np.asarray(bits_b)))


def main():
    rng = np.random.default_rng(42)          # 固定随机种子：任何人跑结果都一致
    fs = PARAMS["fs"]

    # ① 造宿主音频：2 秒白噪声，归一化到 [-1,1]。
    #    白噪声不是真实语音，但测"算法流程是否正确"完全够用；
    #    真实语音数据留给 Phase 2 实验。
    host = rng.standard_normal(fs * 2)
    host = host / np.max(np.abs(host))

    # ② 随机 64 bit 水印
    bits = rng.integers(0, 2, PARAMS["n_bits"])

    # ③ 嵌入
    watermarked = embed(host, bits, PARAMS)

    # ④ 提取
    recovered = extract(watermarked, PARAMS)

    # ⑤ 三项指标
    s = snr_db(host, watermarked)
    b = ber(bits, recovered)
    ok = bool(np.array_equal(bits, recovered))

    print("=" * 60)
    print("Round-trip 测试（无攻击）")
    print("=" * 60)
    print(f"宿主音频   : {len(host)} 样本 = {len(host)/fs:.2f} 秒 @ {fs} Hz")
    print(f"水印位数   : {len(bits)} bit")
    print(f"嵌入强度   : k = {PARAMS['k']}")
    print("-" * 60)
    print(f"SNR        = {s:.2f} dB   （论文要求 > 20 dB）")
    print(f"BER        = {b:.4f}      （论文要求 <= 20%）")
    print(f"完全一致   = {ok}")
    print("-" * 60)
    print("bits      =", list(bits[:16]), "...")
    print("recovered =", list(recovered[:16]), "...")
    print("=" * 60)

    # 三道断言：任一条不过就报错，方便 CI / 队友复跑
    assert ok, "round-trip 失败：嵌入和解码不互逆"
    assert s > 20, "不可感知性不达标：SNR 应 > 20 dB"
    assert b <= 0.2, "BER 不达标：应 <= 20%"
    print("PASS：三项指标全部达标")


if __name__ == "__main__":
    main()
