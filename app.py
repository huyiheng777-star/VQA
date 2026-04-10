"""
VQA - Video Quality Analyzer
音视频全链路质量排障平台 Flask 后端
"""

import os
import json
import subprocess
import tempfile
from datetime import datetime
from flask import Flask, render_template, request, jsonify, send_from_directory
from flask_cors import CORS
from openai import OpenAI

app = Flask(__name__)
CORS(app)
app.config['MAX_CONTENT_LENGTH'] = 500 * 1024 * 1024  # 500MB max
app.config['UPLOAD_FOLDER'] = 'uploads'

# DeepSeek API 配置
DEEPSEEK_API_KEY = "sk-7030698044eb4b4ca57c0b7cd273a9e3"
DEEPSEEK_MODEL = "deepseek-chat"
DEEPSEEK_BASE_URL = "https://api.deepseek.com"

# 创建 DeepSeek API 客户端（兼容 OpenAI 格式）
deepseek_client = OpenAI(
    api_key=DEEPSEEK_API_KEY,
    base_url=DEEPSEEK_BASE_URL
)


def extract_video_metadata(file_path):
    """
    使用 FFmpeg 提取视频元数据
    """
    metadata = {
        "resolution": None,
        "video_bitrate": None,
        "frame_rate": None,
        "video_codec": None,
        "audio_sample_rate": None,
        "audio_bitrate": None,
        "file_size": None,
        "duration": None,
        "audio_codec": None
    }

    # 获取文件大小
    if os.path.exists(file_path):
        metadata["file_size"] = os.path.getsize(file_path)

    # 探测视频流信息
    cmd = [
        'ffprobe', '-v', 'quiet', '-print_format', 'json',
        '-show_format', '-show_streams', file_path
    ]

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if result.returncode == 0:
            data = json.loads(result.stdout)

            # 解析格式信息
            if 'format' in data:
                fmt = data['format']
                metadata["duration"] = float(fmt.get('duration', 0))
                metadata["file_size"] = int(fmt.get('size', metadata.get("file_size", 0)))

            # 解析流信息
            for stream in data.get('streams', []):
                if stream.get('codec_type') == 'video':
                    # 分辨率
                    width = stream.get('width', 0)
                    height = stream.get('height', 0)
                    metadata["resolution"] = f"{width}x{height}"

                    # 帧率
                    fps_str = stream.get('r_frame_rate', '0/1')
                    if '/' in fps_str:
                        num, denom = fps_str.split('/')
                        if int(denom) > 0:
                            metadata["frame_rate"] = round(int(num) / int(denom), 2)

                    # 视频码率 (kbps)
                    bit_rate = stream.get('bit_rate')
                    if bit_rate:
                        metadata["video_bitrate"] = int(bit_rate) // 1000
                    else:
                        metadata["video_bitrate"] = int(int(fmt.get('bit_rate', 0)) // 1000)

                    # 编码格式
                    codec_name = stream.get('codec_name', '').upper()
                    if codec_name == 'h264':
                        metadata["video_codec"] = 'H.264'
                    elif codec_name == 'hevc' or codec_name == 'h265':
                        metadata["video_codec"] = 'H.265'
                    elif codec_name == 'av1':
                        metadata["video_codec"] = 'AV1'
                    else:
                        metadata["video_codec"] = codec_name

                elif stream.get('codec_type') == 'audio':
                    # 音频采样率
                    sample_rate = stream.get('sample_rate')
                    if sample_rate:
                        metadata["audio_sample_rate"] = int(sample_rate) // 1000

                    # 音频码率
                    audio_bit_rate = stream.get('bit_rate')
                    if audio_bit_rate:
                        metadata["audio_bitrate"] = int(audio_bit_rate) // 1000

                    # 音频编码格式
                    audio_codec = stream.get('codec_name', '').upper()
                    metadata["audio_codec"] = audio_codec

    except subprocess.TimeoutExpired:
        return {"error": "FFmpeg timeout"}
    except Exception as e:
        return {"error": str(e)}

    return metadata


def call_deepseek_analysis(metadata):
    """
    调用 DeepSeek API 进行质量分析
    """
    prompt = '''你是一个专业的音视频质量评估专家。请分析以下视频的技术参数，并给出专业的质量评估报告。

## 视频技术参数：
- 分辨率: ''' + str(metadata.get('resolution', 'N/A')) + '''
- 视频码率: ''' + str(metadata.get('video_bitrate', 'N/A')) + ''' kbps
- 帧率: ''' + str(metadata.get('frame_rate', 'N/A')) + ''' fps
- 视频编码: ''' + str(metadata.get('video_codec', 'N/A')) + '''
- 音频采样率: ''' + str(metadata.get('audio_sample_rate', 'N/A')) + ''' kHz
- 音频码率: ''' + str(metadata.get('audio_bitrate', 'N/A')) + ''' kbps
- 音频编码: ''' + str(metadata.get('audio_codec', 'N/A')) + '''
- 文件大小: ''' + str(metadata.get('file_size', 'N/A')) + ''' bytes
- 时长: ''' + str(metadata.get('duration', 'N/A')) + ''' 秒

请按以下 JSON 格式输出分析报告（只输出 JSON，不要有其他内容）：

{
    "quality_score": <0-100的综合质量评分>,
    "issues": [
        {
            "type": "<问题类型，如 '码率过低'、'分辨率不足'、'编码效率低'、'音频采样率异常'>",
            "severity": "<low/medium/high/critical 四选一>",
            "description": "<问题描述>"
        }
    ],
    "chain_analysis": {
        "采集端": {"status": "<ok/warning/error>", "analysis": "<分析说明>", "has_issue": <boolean>},
        "转码端": {"status": "<ok/warning/error>", "analysis": "<分析说明>", "has_issue": <boolean>},
        "传输端": {"status": "<ok/warning/error>", "analysis": "<分析说明>", "has_issue": <boolean>},
        "播放端": {"status": "<ok/warning/error>", "analysis": "<分析说明>", "has_issue": <boolean>}
    },
    "recommendations": [
        {
            "issue_type": "<关联的问题类型>",
            "suggestion": "<具体优化建议>"
        }
    ]
}
'''

    try:
        # 使用 DeepSeek API 进行分析（兼容 OpenAI 格式）
        response = deepseek_client.chat.completions.create(
            model=DEEPSEEK_MODEL,
            messages=[
                {"role": "user", "content": prompt}
            ],
            max_tokens=4096,
            temperature=0.7
        )

        # 解析 DeepSeek 的响应
        if response.choices and len(response.choices) > 0:
            text = response.choices[0].message.content.strip()
            # 尝试解析 JSON
            try:
                # 尝试提取 JSON 部分
                start = text.find('{')
                end = text.rfind('}') + 1
                if start != -1 and end != 0:
                    json_str = text[start:end]
                    return json.loads(json_str)
            except json.JSONDecodeError:
                pass

        return {"error": "Failed to parse DeepSeek response"}

    except Exception as e:
        return {"error": str(e)}


@app.route('/')
def index():
    """渲染主页面"""
    return render_template('index.html')


@app.route('/upload', methods=['POST'])
def upload_video():
    """处理视频上传并返回分析结果"""
    if 'video' not in request.files:
        return jsonify({"error": "No video file provided"}), 400

    file = request.files['video']
    if file.filename == '':
        return jsonify({"error": "Empty filename"}), 400

    # 保存文件
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    filename = f"{timestamp}_{file.filename}"
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)

    # 确保目录存在
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    file.save(filepath)

    try:
        # 提取元数据
        metadata = extract_video_metadata(filepath)

        if 'error' in metadata:
            return jsonify({"error": metadata['error']}), 500

        # 调用 DeepSeek 分析
        analysis = call_deepseek_analysis(metadata)

        return jsonify({
            "metadata": metadata,
            "analysis": analysis,
            "filename": filename
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500

    finally:
        # 清理上传的文件
        if os.path.exists(filepath):
            os.remove(filepath)


@app.route('/api/health', methods=['GET'])
def health_check():
    """健康检查接口"""
    return jsonify({"status": "ok", "timestamp": datetime.now().isoformat()})


if __name__ == '__main__':
    # 确保上传目录存在
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

    app.run(debug=True, host='0.0.0.0', port=5000)
