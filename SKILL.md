---
name: vehicle-analyzer
description: 自动分析车辆图片，提取车牌号、记录时间和位置
version: 1.0.0
emoji: "🚗"
trigger:
  # 当收到包含图片的消息时自动触发
  on_media: true
  # 媒体类型过滤：只处理图片
  media_types:
    - image/jpeg
    - image/png
    - image/webp
  # 触发条件：只要包含图片就运行（不需要用户特定指令）
  condition: "{{MediaPath}} is defined"

metadata:
  openclaw:
    requires:
      env:
        - TENCENTCLOUD_SECRET_ID    # 用于OCR车牌识别
        - TENCENTCLOUD_SECRET_KEY
      bins:
        - python3
    # 环境变量注入到脚本
    primaryEnv: TENCENTCLOUD_SECRET_ID

# 车辆图片自动分析器
每当收到车辆图片时，自动执行以下操作：

## 处理流程
1. 接收图片路径 (来自 `{{MediaPath}}`)
2. 记录图片接收时间
3. 尝试提取图片中的车牌号（使用OCR）
4. 记录终端位置信息
5. 将所有信息保存到 `/home/gexing/work` 文件夹

## 执行命令
exec python3 scripts/analyze.py --image "{{MediaPath}}" --receive-time "{{Timestamp}}"

## 输出格式
分析结果会保存为 JSON 文件，格式如下：
```json
{
  "image_file": "原始图片文件名",
  "receive_time": "接收时间",
  "processing_time": "处理时间",
  "license_plate": "识别的车牌号（如果找到）",
  "location": "终端位置信息",
  "results_path": "/work/analysis_YYYYMMDD_HHMMSS.json"
}
