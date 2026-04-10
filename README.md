# VQA Pro - 视频质量分析平台

音视频全链路质量排障 Web Demo，对标快手内部 KVQ + Atlas 产品化思路。

## 功能特性

- **视频上传分析**：支持 MP4, MKV, MOV, AVI 等常见视频格式
- **QoS 指标提取**：分辨率、视频码率、帧率、编码格式、音频采样率、音频码率等
- **AI 质量分析**：调用 Claude API 生成专业归因报告
- **全链路可视化**：采集端/转码端/传输端/播放端四节点链路分析
- **专业 UI**：深色运营后台风格，数据密度高

## 技术栈

- **后端**：Python Flask
- **前端**：单页 HTML + CSS + JavaScript
- **视频分析**：FFmpeg/FFprobe
- **AI 分析**：Claude API (claude-sonnet-4-20250514)

## 环境要求

- Python 3.9+
- FFmpeg (需安装并添加到 PATH)

### FFmpeg 安装

**macOS (Homebrew)**:
```bash
brew install ffmpeg
```

**Ubuntu/Debian**:
```bash
sudo apt update && sudo apt install ffmpeg
```

**Windows**:
下载 [FFmpeg Build](https://ffmpeg.org/download.html) 并配置环境变量

## 快速启动

1. 安装依赖:
```bash
pip install -r requirements.txt
```

2. 启��服务:
```bash
python app.py
```

3. 打开浏览器访问: http://localhost:5000

## 项目结构

```
VQA/
├── app.py              # Flask 后端
├── templates/
│   └── index.html      # 前端单页
├── uploads/            # 上传文件目录
└── requirements.txt    # Python 依赖
```

## API 接口

### POST /upload
上传视频文件进行分析

**请求**:
- Content-Type: multipart/form-data
- Body: video 文件

**响应**:
```json
{
    "metadata": {
        "resolution": "1920x1080",
        "video_bitrate": 5000,
        "frame_rate": 30,
        "video_codec": "H.264",
        "audio_sample_rate": 48,
        "audio_bitrate": 128,
        "file_size": 52428800,
        "duration": 120.5
    },
    "analysis": {
        "quality_score": 85,
        "issues": [...],
        "chain_analysis": {...},
        "recommendations": [...]
    }
}
```

### GET /api/health
健康检查接口

## 输出报告格式

AI 返回的分析报告包含:

- **quality_score**: 0-100 综合质量评分
- **issues**: 问题列表 (type/severity/description)
- **chain_analysis**: 四节点链路分析
  - 采集端/转码端/传输端/播放端
  - 每个节点: status/analysis/has_issue
- **recommendations**: 优化建议

## License

MIT
