# ReelName 1.3.0 · R283 公开版神经网络组件

本版开放下载，供非商业使用，权重和计算图不含片名索引。这些组件用于研究权重、对比计算图和继续训练，不含原始数据、优化器、完整决策链或文件名真值。完整解析请使用同版本的独立程序、NuGet 或 Docker。

## Safetensors

将 `ReelName-1.3.0.safetensors` 放到 `networks.py` 和 `encoding.py` 同目录。建议使用 Python 3.12、PyTorch 2.11、NumPy 2.5.4 和 safetensors 0.6.2。加载器按组严格校验所有键。

```python
import torch
from encoding import encode
from networks import load_models

nets = load_models("ReelName-1.3.0.safetensors")
tokens = torch.from_numpy(encode(["Example.Show.S02E03.mkv"]))
with torch.inference_mode():
    scores = nets["R111"](tokens)
print(scores.shape)  # [1, 192, 4]
```

五组均为 FP32。`R111.` 是两层双向 GRU，`R122.` 和 `R123.` 是分别训练的自注意力网络，`span.` 是 159→48→16→1 的标题跨度打分器。跨度网络使用两个 Tanh 激活层。继续训练时可对所需组件调用 `train()`，需自行准备数据、损失函数和优化器。

## ONNX

`R111.onnx`、`R122.onnx`、`R123.onnx` 接收 `tokens`（int32），输出 `scores`（float32）。第 0 个时间步为哨兵，后续最多 191 个 Unicode 字符，每个字符编码为两列。GRU 需要完整的 192 个位置。另两个图支持省略掩码覆盖的尾部。四个输出通道分别为起点、终点、季号及集号分数。边界位置在时间轴上取最大值，同分取最早位置。对于两个自注意力网络，部署时先将最终边界分数按 bfloat16 精度舍入，再选位置。若 `0 < left <= right`，对应的 Python 切片为 `name[left-1:right]`。

```python
import onnxruntime as ort
from encoding import encode

session = ort.InferenceSession("R111.onnx", providers=["CPUExecutionProvider"])
scores = session.run(["scores"], {"tokens": encode(["Example.Show.S02E03.mkv"])})[0]
print(scores.shape)
```

`span.onnx` 接收 `features`（float32，形状 [N,159]），输出 `logits`（float32，形状 [N,1]）。N 是同一文件名的候选跨度数。输入包含文字、位置、结构和标题索引特征。此组件不能直接处理原始文件名。发布包内 `runtime/lib/stage135/span.py` 的 `options` 函数定义了特征顺序和索引依赖。

## 分隔符网络

第五组为 joiner，在同一片名的相邻单词间选择空格、连字符、右单引号或冒号加空格。使用 encoding.py 的 encode_boundaries(words) 传入至少两个单词。每个边界使用左右各 8 个字符以及首尾和长度特征。joiner.onnx 的输入为 context（int64，形状 [N,20]），输出为 logits（float32，形状 [N,4]）。选择分数最高的下标，在 encoding.SEP 中查找分隔符。
