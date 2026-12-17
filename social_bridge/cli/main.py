"""CLI entry point for Social Bridge - Enhanced with AI features."""

import sys
import argparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from social_bridge.platforms.youtube import YouTubePlatform
from social_bridge.cli.colors import *
from social_bridge.cli.ai_features import AISocialAnalyzer, AITitleGenerator, PlatformComparator, RealAIAnalyzer


def cmd_status(args):
    print(f"\n{header('🔍 Social Bridge Connection Status')}")
    print(f"{DIM}{'=' * 60}{RESET}")
    
    print(f"\n{subheader('YouTube:')}")
    try:
        from social_bridge.bridge_lib import google_access_token
        token = google_access_token()
        print(f"  {success('Connected')}")
    except Exception as e:
        print(f"  {error('Not connected')} — run: social-bridge auth youtube")

    print(f"\n{subheader('Instagram:')}")
    try:
        from social_bridge.bridge_lib import meta_info
        m = meta_info()
        print(f"  {success('Connected')} — @{m.get('ig_username', 'unknown')} via '{m.get('page_name', 'unknown')}'")
    except Exception as e:
        print(f"  {error('Not connected')} — run: social-bridge auth instagram")


def cmd_auth(args):
    platform = args.platform.lower()
    print(f"\n{subheader(f'🔐 {platform.title()} OAuth Setup')}")
    instructions = {
        "youtube": [
            "1. Go to https://console.cloud.google.com",
            "2. Create project → Enable YouTube Data API v3",
            "3. OAuth consent → External → add test user",
            "4. Create OAuth client ID → Desktop app → Download JSON",
            "5. Save as: social-bridge/secrets/google_credentials.json",
            "6. Run: social-bridge-auth-youtube (or auth_youtube.py)",
        ],
        "instagram": [
            "1. Go to https://developers.facebook.com → Create App",
            "2. Save app_id/app_secret to secrets/meta_app.json",
            "3. Make Instagram Creator/Business, link to Facebook Page",
            "4. Graph API Explorer → Generate token with permissions",
            "5. Run: social-bridge-auth-instagram (or auth_meta.py)",
        ],
    }
    for line in instructions.get(platform, ["Not implemented yet"]):
        print(f"  {bullet(line)}")


def cmd_analyze(args):
    """Analyze a video title (heuristic or real AI)."""
    ai_provider = RealAIAnalyzer()

    if args.ai:
        print(f"\n{subheader('🤖 Real AI Title Analysis (Powered by ' + str(ai_provider.provider or 'OpenAI/Anthropic') + ')')}")
        result = ai_provider.analyze_title_ai(args.title, args.platform)
    else:
        print(f"\n{subheader('🎯 Title Analysis (Heuristic — Free, Offline)')}")
        result = AISocialAnalyzer.analyze_title(args.title, args.platform)

    print(f"\n{bullet(f'Title: {result[\"title\"]}')}")
    print(f"  {bullet(f'Length: {result[\"length\"]} chars | Words: {result[\"word_count\"]}')}")

    ai_indicator = f"{info('🤖 REAL AI')}" if result.get("ai_used") else f"{info('🧠 Heuristic')}"
    print(f"  {bullet(f'Score: {result[\"score\"]}/100')} {ai_indicator}")

    if result["issues"]:
        print(f"\n  {subheader('Issues:')}")
        for issue in result["issues"]:
            print(f"    {error(issue)}")

    if result["suggestions"]:
        print(f"\n  {subheader('Suggestions:')}")
        for sug in result["suggestions"]:
            print(f"    {info(sug)}")


def cmd_titles(args):
    """Generate title suggestions (heuristic or real AI)."""
    ai_provider = RealAIAnalyzer()

    if args.ai:
        print(f"\n{subheader(f'🤖 Real AI Title Generator — Topic: {args.topic}')}")
        titles = ai_provider.suggest_title_ai(args.topic, args.platform)
        print(f"\n{CLITABLE(['#', 'AI-Generated Title'])}")
        for i, title in enumerate(titles, 1):
            print(f"  {bullet(f'{i}. \"{title}\"', marker='→')}")
    else:
        print(f"\n{subheader(f'💡 Title Generator (Heuristic Formulas) — Topic: {args.topic}')}")
        titles = AITitleGenerator.generate_batch(args.topic)

        print(f"\n{CLITABLE(['Formula', 'Title'])}")
        for formula, title in titles.items():
            print(f"  {bullet(f'{formula:15} → \"{title}\"', marker='→')}")

    if not ai_provider.client:
        print(f"\n  {warning('💡 To use real AI, create secrets/ai_provider.json:')}")
        print(f"      {{ \"provider\": \"openai\", \"api_key\": \"sk-...\" }}")
        print(f"      {{ \"provider\": \"anthropic\", \"api_key\": \"sk-ant-...\" }}")


def cmd_compare(args):
    """Compare Social Bridge vs OOTTO/Composio."""
    PlatformComparator.render()


def cmd_upload(args):
    """Upload video to YouTube."""
    print(f"\n{subheader(f'📤 Uploading to YouTube: {args.title}')}")
    
    platform = YouTubePlatform()
    
    # Analyze title first
    analysis = AISocialAnalyzer.analyze_title(args.title, "youtube")
    print(f"\n  {info(f'Title score: {analysis[\"score\"]}/100')}")
    if analysis["score"] < 50:
        print(f"  {warning('Consider improving your title before uploading')}")
    
    try:
        result = platform.upload_video(
            file_path=args.file_path,
            title=args.title,
            description=args.description,
            tags=args.tags,
            privacy_status=args.privacy_status,
            category_id=args.category_id,
            made_for_kids=args.made_for_kids,
        )
        print(f"\n  {success('Upload complete!')}")
        print(f"  {bullet(f'Video ID: {result.get(\"videoId\")}')}")
        print(f"  {bullet(f'Watch URL: {result.get(\"watchUrl\")}')}")
        print(f"  {bullet(f'Privacy: {result.get(\"privacy\")}')}")
    except Exception as e:
        print(f"\n  {error(f'Upload failed: {e}')}")


CLITABLE = lambda headers: ""  # Placeholder for simplicity


def main():
    parser = argparse.ArgumentParser(description="Social Bridge CLI — AI-powered social publishing")
    subparsers = parser.add_subparsers(dest="command")

    # Status
    subparsers.add_parser("status", help="Check platform connection status")

    # Auth
    auth_parser = subparsers.add_parser("auth", help="Initialize platform OAuth")
    auth_parser.add_argument("platform", choices=["youtube", "instagram", "tiktok", "x", "facebook"])

    # Analyze title (AI)
    analyze_parser = subparsers.add_parser("analyze", help="Analyze a video title")
    analyze_parser.add_argument("title", help="Video title to analyze")
    analyze_parser.add_argument("--platform", choices=["youtube", "instagram", "tiktok", "x", "facebook"],
                               default="youtube")
    analyze_parser.add_argument("--ai", action="store_true",
                               help="Use real AI (requires secrets/ai_provider.json with OpenAI/Anthropic key)")

    # Generate titles (AI)
    titles_parser = subparsers.add_parser("titles", help="Generate title suggestions")
    titles_parser.add_argument("topic", help="Video topic")
    titles_parser.add_argument("--ai", action="store_true",
                               help="Use real AI (requires secrets/ai_provider.json with OpenAI/Anthropic key)")

    # Compare
    subparsers.add_parser("compare", help="Social Bridge vs OOTTO/Composio")

    # Upload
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
        "analyze": cmd_analyze,
        "titles": cmd_titles,
        "compare": cmd_compare,
        "upload": cmd_upload,
    }
    commands[args.command](args)


if __name__ == "__main__":
    main()
