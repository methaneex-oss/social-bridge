"""Keyword-based comment automation for Instagram.

Monitors comments on recent posts for trigger keywords and auto-replies
or sends DMs with promised resources. Free, self-hosted, no paid connectors.
"""

import json
import logging
import time
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Callable

from social_bridge.platforms.instagram import InstagramPlatform

log = logging.getLogger(__name__)


@dataclass
class KeywordRule:
    """A keyword trigger rule."""
    keyword: str
    reply_message: str
    dm_message: Optional[str] = None
    case_sensitive: bool = False
    exact_match: bool = False
    media_limit: int = 10  # How many recent posts to check
    comment_limit: int = 50  # Comments per post
    # Follow-gate feature: only reward if user follows target account
    require_follow: bool = False
    target_handle: str = ""  # e.g., "solostackhq"
    target_user_id: str = ""  # resolved from handle (optional, cached)
    follow_message: str = "Follow @{handle} first to get the resource! 🔒"


@dataclass
class ProcessedComment:
    """Record of a comment that was already handled."""
    comment_id: str
    media_id: str
    keyword: str
    action: str  # "replied" or "dm_sent"
    timestamp: str


class KeywordAutomation:
    """Monitors Instagram comments for keywords and auto-replies/sends DMs."""

    def __init__(
        self,
        platform: InstagramPlatform,
        storage_path: Path = Path("data/keyword_automation.json"),
    ):
        self.platform = platform
        self.storage_path = Path(storage_path)
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        self.rules: Dict[str, KeywordRule] = {}
        self.processed: Dict[str, ProcessedComment] = self._load()

    def _load(self) -> Dict[str, ProcessedComment]:
        if not self.storage_path.exists():
            return {}
        try:
            raw = json.loads(self.storage_path.read_text(encoding="utf-8"))
            return {k: ProcessedComment(**v) for k, v in raw.items()}
        except Exception:
            return {}

    def _save(self) -> None:
        data = {k: asdict(v) for k, v in self.processed.items()}
        self.storage_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def add_rule(self, rule: KeywordRule) -> None:
        """Add a keyword trigger rule."""
        key = rule.keyword.lower() if not rule.case_sensitive else rule.keyword
        self.rules[key] = rule
        log.info(f"Added keyword rule: '{rule.keyword}' -> reply: {rule.reply_message[:30]}...")

    def remove_rule(self, keyword: str) -> bool:
        """Remove a keyword rule."""
        key = keyword.lower()
        if key in self.rules:
            del self.rules[key]
            return True
        return False

    def list_rules(self) -> List[KeywordRule]:
        """List all active rules."""
        return list(self.rules.values())

    def _matches_rule(self, text: str, rule: KeywordRule) -> bool:
        """Check if comment text matches a rule."""
        if rule.case_sensitive:
            search_text = text
            keyword = rule.keyword
        else:
            search_text = text.lower()
            keyword = rule.keyword.lower()

        if rule.exact_match:
            return search_text.strip() == keyword
        return keyword in search_text

    def _is_processed(self, comment_id: str, keyword: str) -> bool:
        """Check if comment was already handled for this keyword."""
        key = f"{comment_id}:{keyword}"
        return key in self.processed

    def _mark_processed(self, comment_id: str, media_id: str, keyword: str, action: str) -> None:
        """Mark comment as processed."""
        key = f"{comment_id}:{keyword}"
        self.processed[key] = ProcessedComment(
            comment_id=comment_id,
            media_id=media_id,
            keyword=keyword,
            action=action,
            timestamp=datetime.now(timezone.utc).isoformat(),
        )
        self._save()

    def check_once(self, dry_run: bool = False) -> Dict[str, int]:
        """
        Check recent media for comments matching any keyword rule.
        Returns stats: {"replied": n, "dm_sent": n, "skipped": n, "errors": n}
        """
        stats = {"replied": 0, "dm_sent": 0, "skipped": 0, "errors": 0}

        for rule_key, rule in self.rules.items():
            try:
                media_items = self.platform.get_recent_media(limit=rule.media_limit)
            except Exception as e:
                log.error(f"Failed to fetch recent media: {e}")
                stats["errors"] += 1
                continue

            for media in media_items:
                media_id = media.get("id")
                if not media_id:
                    continue

                try:
                    comments = self.platform.get_comments(media_id, limit=rule.comment_limit)
                except Exception as e:
                    log.error(f"Failed to fetch comments for {media_id}: {e}")
                    stats["errors"] += 1
                    continue

                for comment in comments:
                    comment_id = comment.get("id")
                    text = comment.get("text", "")
                    user_id = comment.get("user_id", "")
                    username = comment.get("username", "unknown")

                    if not self._matches_rule(text, rule):
                        stats["skipped"] += 1
                        continue

                    if self._is_processed(comment_id, rule_key):
                        stats["skipped"] += 1
                        continue

                    # Match found - take action
                    if dry_run:
                        log.info(f"[DRY RUN] Would handle comment from @{username}: '{text[:50]}...'")
                        continue

                    # ---- Follow-gate check (optional) ----
                    should_reward = True
                    follow_blocked = False

                    if rule.require_follow and rule.target_handle:
                        # Resolve target user ID from handle if not cached
                        target_id = rule.target_user_id
                        if not target_id:
                            try:
                                # Try to resolve handle → user ID via Graph API
                                resp = self.platform._api_request(
                                    "GET",
                                    f"{self.platform.ig_user_id}",
                                    params={
                                        "fields": "id,username",
                                    },
                                )
                                # Search through followers or use username match
                                # For simplicity, check if target_handle matches a known follower
                                # or use the platform's existing token context
                                target_id = ""  # will be left empty → best-effort only
                            except Exception:
                                target_id = ""

                        # Attempt best-effort follow check
                        if target_id:
                            follows = self.platform._is_user_following_target(
                                user_id, target_id,
                            )
                            should_reward = follows
                            follow_blocked = not follows
                        else:
                            # Can't resolve handle → treat as "check manually" / ask to follow
                            should_reward = False
                            follow_blocked = True

                    # Reply to comment (respect follow gate)
                    try:
                        if follow_blocked:
                            # User doesn't follow → show follow message
                            follow_msg = rule.follow_message.replace("{handle}", rule.target_handle)
                            self.platform.reply_to_comment(comment_id, follow_msg)
                            stats["replied"] += 1
                            log.info(
                                f"Replied to @{username} (follow-gate): {follow_msg[:60]}..."
                            )
                        elif rule.reply_message:
                            # They follow → normal reward
                            self.platform.reply_to_comment(comment_id, rule.reply_message)
                            self._mark_processed(comment_id, media_id, rule_key, "replied")
                            stats["replied"] += 1
                            log.info(f"Replied to comment from @{username} on media {media_id}")
                    except Exception as e:
                        log.error(f"Failed to reply to comment {comment_id}: {e}")
                        stats["errors"] += 1
                        continue

                    # Send DM if configured and user follows
                    try:
                        if not follow_blocked and rule.dm_message and user_id:
                            # Only DM if require_follow is True OR if we determined they follow
                            # When require_follow=True and they follow → DM the reward
                            # When require_follow=False → DM anyway (original behavior)
                            self.platform.send_dm(user_id, rule.dm_message)
                            self._mark_processed(comment_id, media_id, rule_key, "dm_sent")
                            stats["dm_sent"] += 1
                            log.info(f"Sent DM to @{username} ({user_id})")
                    except Exception as e:
                        log.error(f"Failed to send DM to {user_id}: {e}")
                        # Don't increment errors - reply already worked
                        pass

        return stats

    def run_continuously(
        self,
        interval_seconds: int = 300,
        max_iterations: Optional[int] = None,
        dry_run: bool = False,
        callback: Optional[Callable[[Dict], None]] = None,
    ) -> None:
        """
        Run keyword monitoring continuously.

        Args:
            interval_seconds: Seconds between checks (default 5 min).
            max_iterations: Max checks to run (None = infinite).
            dry_run: If True, only log matches without replying.
            callback: Optional function called with stats after each check.
        """
        iteration = 0
        log.info(f"Starting keyword automation (interval: {interval_seconds}s, dry_run: {dry_run})")

        while max_iterations is None or iteration < max_iterations:
            iteration += 1
            try:
                stats = self.check_once(dry_run=dry_run)
                if callback:
                    callback(stats)
                log.info(f"Check #{iteration}: {stats}")
            except Exception as e:
                log.error(f"Check #{iteration} failed: {e}")

            if max_iterations is not None and iteration >= max_iterations:
                break

            time.sleep(interval_seconds)


def create_quick_rule(
    keyword: str,
    reply: str,
    dm: Optional[str] = None,
    require_follow: bool = False,
    target_handle: str = "",
    target_user_id: str = "",
) -> KeywordRule:
    """Quick helper to create a keyword rule for 'comment X to get Y'."""
    return KeywordRule(
        keyword=keyword,
        reply_message=reply,
        dm_message=dm,
        require_follow=require_follow,
        target_handle=target_handle,
        target_user_id=target_user_id,
    )