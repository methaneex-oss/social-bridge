"""CLI entry point for Social Bridge."""

import sys
import argparse
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from social_bridge.platforms.youtube import YouTubePlatform
from social_bridge.bridge_lib import google_access_token, meta_info, load_json


def check_youtube():
    try:
        token = google_access_token()
        import subprocess
        hf = "/tmp/yt_headers_" + str(hash(token)) + ".txt"
        bf = "/tmp/yt_body_" + str(hash(token)) + ".txt"
        cmd = ["curl", "-s", "--max-time", "180", "-X", "GET", "-D", hf, "-o", bf, "-w", "%{http_code}",
               "-H", f"Authorization: Bearer {token}",
               "https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true"]
        out = subprocess.run(cmd, capture_output=True, text=True)
        status = int(out.stdout.strip()[-3:])
        if status >= 400:
            raise RuntimeError(f"HTTP {status}")
        raw = open(bf).read()
        channel = json.loads(raw)["items"][0]["snippet"]["title"]
        print(f"✅ YouTube connected: @ {channel}")
    except Exception as e:
        print(f"❌ YouTube not connected: {e}")


def check_instagram():
    try:
        m = meta_info()
        username = m.get("ig_username", "unknown")
        page_name = m.get("page_name", "unknown")
        print(f"✅ Instagram connected: @{username} via Page '{page_name}'")
    except Exception as e:
        print(f"❌ Instagram not connected: {e}")


def cmd_status(args):
    print("🔍 Social Bridge Connection Status\n")
    print("YouTube:")
    check_youtube()
    print("\nInstagram:")
    check_instagram()
    print("\nOther platform credentials:")
    for name in ["meta_app.json", "tiktok_token.json", "x_token.json", "facebook_token.json"]:
        exists = bool(load_json(name))
        print(f"   {'✅' if exists else '❌'} {name}")


def cmd_auth(args):
    platform = args.platform.lower()
    print(f"🔐 {platform.title()} auth setup instructions:")
    print(f"   See: docs/platforms/{platform}.md")


def cmd_web(args):
    print("🌐 Social Bridge Web UI")
    print("   Run: social-bridge-web")
    print("   Or: python3 -m social_bridge.web.server")


def cmd_upload(args):
    platform_obj = YouTubePlatform()
    print(f"📤 Uploading to YouTube: {args.title}")
    try:
        result = platform_obj.upload_video(
            file_path=args.file_path,
            title=args.title,
            description=args.description,
            tags=args.tags,
            privacy_status=args.privacy_status,
            category_id=args.category_id,
            made_for_kids=args.made_for_kids,
        )
        print(f"✅ Upload complete!")
        print(f"   Video ID: {result.get('videoId')}")
        print(f"   Watch URL: {result.get('watchUrl')}")
        print(f"   Privacy: {result.get('privacy')}")
    except Exception as e:
        print(f"❌ Upload failed: {e}")


def main():
    parser = argparse.ArgumentParser(description="Social Bridge CLI — free social publishing")
    subparsers = parser.add_subparsers(dest="command")

    subparsers.add_parser("status", help="Check platform connection status")

    auth_parser = subparsers.add_parser("auth", help="Initialize platform OAuth")
    auth_parser.add_argument("platform", choices=["youtube", "instagram", "tiktok", "x", "facebook"])

    subparsers.add_parser("web", help="Start the web UI")

    upload_parser = subparsers.add_parser("upload", help="Upload video to a platform")
    upload_parser.add_argument("platform", choices=["youtube"])
    upload_parser.add_argument("file_path")
    upload_parser.add_argument("title")
    upload_parser.add_argument("--description", default="")
    upload_parser.add_argument("--tags", nargs="*", default=[])
    upload_parser.add_argument("--privacy-status", choices=["private", "unlisted", "public"],
                               default="private")
    upload_parser.add_argument("--category-id", default="22")
    upload_parser.add_argument("--made-for-kids", action="store_true")

    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        sys.exit(1)

    commands = {
        "status": cmd_status,
        "auth": cmd_auth,
        "web": cmd_web,
        "upload": cmd_upload,
    }
    commands[args.command](args)


if __name__ == "__main__":
    main()