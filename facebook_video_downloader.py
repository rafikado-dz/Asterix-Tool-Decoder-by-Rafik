#!/usr/bin/env python3
"""
Facebook Video Downloader - par Rafik
Utilise yt-dlp pour télécharger des vidéos Facebook.

Prérequis:
    pip install yt-dlp

Usage:
    python facebook_video_downloader.py <URL>
    python facebook_video_downloader.py  (mode interactif)
"""

import subprocess
import sys
import shutil
import os


def check_ytdlp():
    if shutil.which("yt-dlp"):
        return True
    print("yt-dlp n'est pas installé. Installation en cours...")
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "yt-dlp"])
        return True
    except subprocess.CalledProcessError:
        print("Erreur: impossible d'installer yt-dlp.")
        print("Essayez manuellement: pip install yt-dlp")
        return False


def download_video(url, output_dir=None):
    if output_dir is None:
        output_dir = os.path.join(os.path.expanduser("~"), "Downloads")
    os.makedirs(output_dir, exist_ok=True)

    output_template = os.path.join(output_dir, "%(title).80s.%(ext)s")

    cmd = [
        "yt-dlp",
        "--no-check-certificates",
        "-f", "best",
        "-o", output_template,
        "--restrict-filenames",
        "--print", "after_move:filepath",
        url,
    ]

    print(f"Téléchargement en cours depuis: {url}")
    print(f"Dossier de destination: {output_dir}")
    print("-" * 50)

    try:
        result = subprocess.run(cmd, check=True, text=True, capture_output=True)
        filepath = result.stdout.strip().split("\n")[-1]
        print("-" * 50)
        print(f"Vidéo téléchargée avec succès!")
        print(f"Fichier: {filepath}")
        return filepath
    except subprocess.CalledProcessError as e:
        print(f"Erreur lors du téléchargement:")
        print(e.stderr)
        return None


def main():
    if not check_ytdlp():
        sys.exit(1)

    if len(sys.argv) > 1:
        url = sys.argv[1]
    else:
        url = input("Entrez l'URL de la vidéo Facebook: ").strip()

    if not url:
        print("Erreur: aucune URL fournie.")
        sys.exit(1)

    output_dir = None
    if len(sys.argv) > 2:
        output_dir = sys.argv[2]

    result = download_video(url, output_dir)
    if result is None:
        sys.exit(1)


if __name__ == "__main__":
    main()
