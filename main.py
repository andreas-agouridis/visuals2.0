#!/usr/bin/env python3
"""
Usage:
  python main.py --song song.mp3 --artwork cover.png --title "Song Name" --artist "Artist Name" [options]
"""

import argparse
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from visualizer import Visualizer


def main():
    parser = argparse.ArgumentParser(
        prog='visual2.0',
        description='Generate a beautiful music visualizer video from a song and artwork.',
        epilog='Example: python main.py --song track.mp3 --artwork cover.png --title "My Song" --artist "My Band" --colors "#FF6B6B" "#4ECDC4"'
    )

    parser.add_argument(
        '--song', '-s',
        required=True,
        help='Path to the audio file (mp3, wav, flac, m4a, etc.)'
    )
    parser.add_argument(
        '--artwork', '-a',
        required=True,
        help='Path to the artwork image (png, jpg, etc.)'
    )
    parser.add_argument(
        '--title', '-t',
        required=True,
        help='Song title displayed on the visualizer'
    )
    parser.add_argument(
        '--artist', '-r',
        default='Unknown Artist',
        help='Artist name displayed on the visualizer'
    )
    parser.add_argument(
        '--colors', '-c',
        nargs='+',
        default=['#6C63FF', '#FF6584', '#43E97B', '#F7971E'],
        help='Color hex codes for the visualizer theme (e.g. "#FF0000 "#00FF00")'
    )
    parser.add_argument(
        '--output', '-o',
        default='visualizer_video.mp4',
        help='Output video file path (default: visualizer_video.mp4)'
    )
    parser.add_argument(
        '--fps',
        type=int,
        default=30,
        choices=[15, 24, 30, 60],
        help='Frames per second (default: 30)'
    )
    parser.add_argument(
        '--quality', '-q',
        default='high',
        choices=['draft', 'medium', 'high'],
        help='Render quality (default: high)'
    )

    args = parser.parse_args()

    if not os.path.isfile(args.song):
        print(f"Error: song file not found: {args.song}")
        sys.exit(1)
    if not os.path.isfile(args.artwork):
        print(f"Error: artwork file not found: {args.artwork}")
        sys.exit(1)

    output = args.output
    if not output.lower().endswith('.mp4'):
        output += '.mp4'

    print("=" * 60)
    print("  Visual2.0 — Music Visualizer Generator")
    print("=" * 60)
    print(f"  Song:    {args.song}")
    print(f"  Artwork: {args.artwork}")
    print(f"  Title:   {args.title}")
    print(f"  Artist:  {args.artist}")
    print(f"  Colors:  {', '.join(args.colors)}")
    print(f"  Quality: {args.quality}")
    print(f"  FPS:     {args.fps}")
    print(f"  Output:  {output}")
    print("=" * 60)

    viz = Visualizer(
        audio_path=args.song,
        artwork_path=args.artwork,
        song_name=args.title,
        artist_name=args.artist,
        colors=args.colors
    )

    viz.render(output, fps=args.fps, quality=args.quality)


if __name__ == '__main__':
    main()
