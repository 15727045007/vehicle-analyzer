#!/usr/bin/env python3
"""
车辆图片自动分析脚本
功能：提取车牌号、记录经纬度和时间，保存到/work文件夹
"""

import os
import sys
import json
import argparse
import base64
import datetime
import subprocess
import re
from pathlib import Path

def get_location_coordinates():
    """
    获取终端的经纬度坐标
    返回格式: {"lat": 纬度, "lng": 经度, "source": "数据来源"}
    """
    location = {
        "lat": None,
        "lng": None,
        "accuracy": None,
        "source": None,
        "timestamp": datetime.datetime.now().isoformat()
    }
    
    # 方法1: 尝试通过GPS设备获取（如果有）
    gps_location = get_gps_from_device()
    if gps_location:
        location.update(gps_location)
        location["source"] = "gps_device"
        return location
    
    # 方法2: 通过IP地址获取经纬度（最常用）
    ip_location = get_location_from_ip()
    if ip_location:
        location.update(ip_location)
        location["source"] = "ip_geolocation"
        return location
    
    # 方法3: 尝试从网络接口获取（某些云服务器有元数据服务）
    cloud_location = get_location_from_cloud_metadata()
    if cloud_location:
        location.update(cloud_location)
        location["source"] = "cloud_metadata"
        return location
    
    # 如果都失败了，返回空坐标
    return location

def get_gps_from_device():
    """
    从GPS设备获取经纬度（如果有硬件）
    示例：从串口读取GPS模块数据
    """
    # 这里需要根据你的实际GPS设备进行配置
    # 以下是示例代码框架
    try:
        # 尝试读取常见的GPS设备文件
        gps_devices = ["/dev/ttyUSB0", "/dev/ttyACM0", "/dev/gps0"]
        for dev in gps_devices:
            if os.path.exists(dev):
                # 这里需要根据你的GPS模块协议解析数据
                # 例如使用 gpsd 服务
                result = subprocess.run(
                    ["gpspipe", "-w", "-n", "10"],
                    capture_output=True,
                    text=True,
                    timeout=5
                )
                # 解析JSON格式的GPS数据
                for line in result.stdout.split('\n'):
                    if '"lat":' in line and '"lon":' in line:
                        data = json.loads(line)
                        if "lat" in data and "lon" in data:
                            return {
                                "lat": float(data["lat"]),
                                "lng": float(data["lon"]),
                                "accuracy": data.get("alt", None)
                            }
    except Exception as e:
        print(f"GPS设备读取失败: {e}")
    
    return None

def get_location_from_ip():
    """
    通过IP地址获取经纬度
    使用多个备用API以提高成功率
    """
    apis = [
        # API 1: ip-api.com (免费, 无限制)
        {
            "url": "http://ip-api.com/json/",
            "parser": lambda data: {
                "lat": data.get("lat"),
                "lng": data.get("lon"),
                "accuracy": None,
                "city": data.get("city"),
                "country": data.get("country")
            } if data.get("status") == "success" else None
        },
        # API 2: ipinfo.io (需要token，但更精确)
        {
            "url": "https://ipinfo.io/json",
            "parser": lambda data: {
                "lat": float(data.get("loc", ",").split(",")[0]) if data.get("loc") else None,
                "lng": float(data.get("loc", ",").split(",")[1]) if data.get("loc") else None,
                "accuracy": None,
                "city": data.get("city"),
                "country": data.get("country")
            } if data.get("loc") else None
        },
        # API 3: ipapi.co (备用)
        {
            "url": "https://ipapi.co/json/",
            "parser": lambda data: {
                "lat": data.get("latitude"),
                "lng": data.get("longitude"),
                "accuracy": None,
                "city": data.get("city"),
                "country": data.get("country_name")
            } if data.get("latitude") else None
        }
    ]
    
    for api in apis:
        try:
            result = subprocess.run(
                ["curl", "-s", "--max-time", "3", api["url"]],
                capture_output=True,
                text=True,
                timeout=5
            )
            if result.returncode == 0:
                data = json.loads(result.stdout)
                location = api["parser"](data)
                if location and location["lat"] is not None and location["lng"] is not None:
                    print(f"✅ 通过 {api['url']} 获取到位置: {location['lat']}, {location['lng']}")
                    return location
        except Exception as e:
            print(f"API {api['url']} 失败: {e}")
            continue
    
    return None

def get_location_from_cloud_metadata():
    """
    从云服务商元数据服务获取位置（适用于云服务器）
    """
    # AWS EC2 元数据服务
    try:
        # 获取实例的可用区
        result = subprocess.run(
            ["curl", "-s", "--max-time", "2", "http://169.254.169.254/latest/meta-data/placement/availability-zone"],
            capture_output=True,
            text=True
        )
        if result.returncode == 0:
            zone = result.stdout.strip()
            # 可用区名称包含区域信息，例如 us-east-1a
            # 这里可以映射到大致经纬度
            zone_to_coords = {
                "us-east-1a": {"lat": 38.13, "lng": -78.45},  # 弗吉尼亚北部
                "cn-north-1a": {"lat": 39.90, "lng": 116.40},  # 北京
                # 添加更多映射...
            }
            # 提取区域前缀
            region = re.sub(r'[a-z]$', '', zone)
            if region in zone_to_coords:
                return zone_to_coords[region]
    except:
        pass
    
    return None

# 替换 recognize_license_plate 函数
def recognize_license_plate(image_path):
    """
    使用 PaddleOCR 本地识别车牌号（完全免费，无需API Key）
    安装：pip install paddlepaddle paddleocr
    """
    try:
        from paddleocr import PaddleOCR
        
        # 初始化OCR（首次运行会自动下载模型，约100MB）
        ocr = PaddleOCR(use_angle_cls=True, lang='ch')
        
        # 识别图片
        result = ocr.ocr(image_path, cls=True)
        
        # 解析结果，寻找可能的车牌号（通常符合车牌格式）
        license_plate = None
        for line in result:
            for word_info in line:
                text = word_info[1][0]
                confidence = word_info[1][1]
                
                # 简单判断：7-8位字符，包含字母和数字（可根据需要调整）
                if len(text) >= 7 and len(text) <= 8 and any(c.isdigit() for c in text):
                    if confidence > 0.7:  # 置信度阈值
                        license_plate = {
                            "plate_number": text,
                            "confidence": confidence,
                            "source": "PaddleOCR"
                        }
                        break
        
        return license_plate
    except Exception as e:
        print(f"OCR识别失败: {e}")
        return None

def get_gps_from_image(image_path):
    """从图片EXIF中提取GPS信息"""
    try:
        from PIL import Image
        from PIL.ExifTags import TAGS, GPSTAGS
        
        image = Image.open(image_path)
        exif = image.getexif()
        
        if not exif:
            return None
        
        gps_info = {}
        for tag_id, value in exif.items():
            tag = TAGS.get(tag_id, tag_id)
            if tag == "GPSInfo":
                for gps_tag in value:
                    gps_field = GPSTAGS.get(gps_tag, gps_tag)
                    gps_info[gps_field] = value[gps_tag]
                return gps_info
    except Exception as e:
        print(f"EXIF提取失败: {e}")
    return None

def main():
    parser = argparse.ArgumentParser(description="车辆图片自动分析")
    parser.add_argument("--image", required=True, help="图片文件路径")
    parser.add_argument("--receive-time", help="图片接收时间")
    
    args = parser.parse_args()
    
    # 检查图片是否存在
    image_path = args.image
    if not os.path.exists(image_path):
        print(f"❌ 错误: 图片文件不存在 - {image_path}")
        return 1
    
    # 获取当前处理时间
    now = datetime.datetime.now()
    
    # 准备结果数据
    result = {
        "image_file": os.path.basename(image_path),
        "receive_time": args.receive_time or now.isoformat(),
        "processing_time": now.isoformat(),
        "license_plate": None,
        "coordinates": None,  # 改为coordinates字段
        "results_path": None
    }
    
    # 1. 提取车牌号
    print(f"🔍 正在分析图片: {image_path}")
    plate_result = recognize_license_plate(image_path)
    if plate_result:
        result["license_plate"] = plate_result
        print(f"✅ 识别到车牌: {plate_result.get('plate_number')}")
    else:
        print("ℹ️ 未识别到车牌")
    
    # 2. 获取经纬度坐标
    print("📍 正在获取位置坐标...")
    coordinates = get_location_coordinates()
    result["coordinates"] = coordinates
    
    if coordinates.get("lat") and coordinates.get("lng"):
        print(f"✅ 获取到坐标: {coordinates['lat']}, {coordinates['lng']} (来源: {coordinates['source']})")
    else:
        print("⚠️ 未能获取到精确坐标")
    
    # 3. 保存结果到/work文件夹
    work_dir = Path("/work")
    work_dir.mkdir(parents=True, exist_ok=True)
    
    # 生成文件名: analysis_YYYYMMDD_HHMMSS.json
    filename = f"analysis_{now.strftime('%Y%m%d_%H%M%S')}.json"
    result_path = work_dir / filename
    result["results_path"] = str(result_path)
    
    # 写入JSON文件
    with open(result_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    
    print(f"💾 结果已保存到: {result_path}")
    
    # 可选：复制原始图片到work目录
    try:
        import shutil
        image_copy = work_dir / f"image_{now.strftime('%Y%m%d_%H%M%S')}{Path(image_path).suffix}"
        shutil.copy2(image_path, image_copy)
        print(f"🖼️ 原始图片已复制到: {image_copy}")
        result["image_copy"] = str(image_copy)
    except Exception as e:
        print(f"⚠️ 复制图片失败: {e}")
    
    # 返回给OpenClaw的响应（会显示在聊天中）
    response = f"""🚗 **车辆图片分析完成**

📸 **图片**: {os.path.basename(image_path)}
🕐 **接收时间**: {result['receive_time']}
🕒 **处理时间**: {now.strftime('%Y-%m-%d %H:%M:%S')}

"""

    if plate_result:
        response += f"🔢 **车牌号**: `{plate_result.get('plate_number')}`\n"
        if plate_result.get('plate_color'):
            response += f"🎨 **车牌颜色**: {plate_result.get('plate_color')}\n"
    else:
        response += f"🔢 **车牌号**: 未识别到\n"

    if coordinates.get("lat") and coordinates.get("lng"):
        response += f"📍 **经纬度**: `{coordinates['lat']}, {coordinates['lng']}`\n"
        response += f"📡 **定位来源**: {coordinates['source']}\n"
        if coordinates.get("city"):
            response += f"🏙️ **城市**: {coordinates.get('city', '未知')}\n"
    else:
        response += f"📍 **经纬度**: 无法获取\n"

    response += f"\n💾 **数据文件**: `{result_path}`"
    
    print("\n" + "="*50)
    print(response)
    print("="*50)
    
    return 0

if __name__ == "__main__":
    sys.exit(main())
