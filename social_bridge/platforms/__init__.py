"""Platform connectors for Social Bridge."""

from .youtube import YouTubePlatform
from .instagram import InstagramPlatform
from .tiktok import TikTokPlatform
from .x import XPlatform

PLATFORM_CLASSES = {
    "youtube": YouTubePlatform,
    "instagram": InstagramPlatform,
    "tiktok": TikTokPlatform,
    "x": XPlatform,
}

SUPPORTED_PLATFORMS = list(PLATFORM_CLASSES.keys())

__all__ = [
    "YouTubePlatform",
    "InstagramPlatform",
    "TikTokPlatform",
    "XPlatform",
    "FacebookPlatform",
    "PLATFORM_CLASSES",
    "SUPPORTED_PLATFORMS",
]
