# Visual2.0

## Start

```bash
pip install -r requirements.txt
python main.py -s song.mp3 -a cover.png -t "My Song" -r "My Band"
```

## Options

| Flag | Description |
|------|-------------|
| `-s, --song` | Audio file (mp3, wav, flac, m4a, etc.) |
| `-a, --artwork` | Artwork image (png, jpg) |
| `-t, --title` | Song title |
| `-r, --artist` | Artist name (default: Unknown Artist) |
| `-c, --colors` | 1-4 hex color codes for theme |
| `-o, --output` | Output path (default: visualizer_video.mp4) |
| `-q, --quality` | draft / medium / high (default: high) |
| `--fps` | 15, 24, 30, or 60 (default: 30) |

## Example

```bash
python main.py \
  -s "My Song.mp3" \
  -a "Album Art.png" \
  -t "My Song" \
  -r "My Band" \
  -c "#FF6B6B" "#4ECDC4" "#45B7D1" \
  -o output.mp4 \
  -q high \
  --fps 30
```
