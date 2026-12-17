"""AI-powered features for Social Bridge CLI - Title optimization, SEO, Analytics."""

from typing import List, Dict, Optional
from pathlib import Path
import json
import os

from .colors import *


class AISocialAnalyzer:
    """AI-powered social media analysis and optimization."""

    @staticmethod
    def analyze_title(title: str, platform: str = "youtube") -> Dict[str, any]:
        """Analyze and score a title, suggest improvements."""
        analysis = {
            "title": title,
            "length": len(title),
            "word_count": len(title.split()),
            "score": 0,
            "issues": [],
            "suggestions": [],
            "emoji_count": sum(1 for c in title if ord(c) > 0x2500),
        }

        # Score based on platform best practices
        if platform == "youtube":
            optimal_min, optimal_max = 60, 70
            if analysis["length"] < 30:
                analysis["issues"].append("Title too short — YouTube favors 60-70 chars")
                analysis["suggestions"].append("Add more descriptive keywords")
            elif analysis["length"] > 100:
                analysis["issues"].append("Title too long — gets truncated in search")
                analysis["suggestions"].append("Keep under 100 characters")
            else:
                analysis["score"] += 30

            if analysis["emoji_count"] > 3:
                analysis["issues"].append("Too many emojis — reduces professionalism")
            elif analysis["emoji_count"] >= 1:
                analysis["score"] += 10

            # Check for power words
            power_words = ["free", "best", "how to", "secret", "ultimate", "guide",
                          "mistake", "wrong", "fix", "2024", "2025", "easy", "fast"]
            found = [w for w in power_words if w.lower() in title.lower()]
            if found:
                analysis["score"] += len(found) * 10
                analysis["suggestions"].append(f"Power words found: {', '.join(found)}")

        analysis["score"] = min(100, analysis["score"])
        return analysis

    @staticmethod
    def suggest_title(title: str, topic: str, platform: str = "youtube") -> List[str]:
        """Generate improved title suggestions."""
        suggestions = []

        if platform == "youtube":
            suggestions.append(f"How to {topic}: Complete Guide for Beginners")
            suggestions.append(f"{topic} Mistakes You Must Avoid (Stop Doing This)")
            suggestions.append(f"{topic}: The Ultimate Tutorial 2025")
            suggestions.append(f"Why Your {topic} Isn't Working — And How to Fix It")
            suggestions.append(f"{topic} vs Alternatives: Which One Wins?")

        return suggestions[:5]

    @staticmethod
    def analyze_hashtags(hashtags: List[str]) -> Dict[str, any]:
        """Analyze hashtag quality."""
        return {
            "count": len(hashtags),
            "valid": all(h.startswith("#") for h in hashtags),
            "recommendation": "Use 3-5 relevant hashtags per post",
            "score": min(100, len(hashtags) * 20),
        }

    @staticmethod
    def estimate_viral_potential(views: int, subs: int, likes: int, comments: int) -> Dict[str, any]:
        """Estimate viral potential based on metrics."""
        if subs == 0:
            engagement_rate = 0
        else:
            engagement_rate = (likes + comments) / subs * 100

        potential = "Low"
        if engagement_rate > 5:
            potential = "High"
        elif engagement_rate > 2:
            potential = "Medium"

        return {
            "engagement_rate": round(engagement_rate, 2),
            "potential": potential,
            "score": min(100, int(engagement_rate * 10)),
        }


class AITitleGenerator:
    """Generate viral-worthy titles using proven formulas."""

    FORMULAS = {
        "curiosity": "The {topic} Secret Nobody Tells You",
        "mistake": "Stop Doing {topic} Wrong — Do This Instead",
        "comparison": "{topic} vs {alternative}: Which Is Better?",
        "howto": "How to {topic} in Under 60 Seconds",
        "listicle": "7 {topic} Hacks You Need to Know",
        "controversial": "Why Everyone Is Wrong About {topic}",
        "tutorial": "{topic} Tutorial: Step-by-Step Guide",
    }

    @staticmethod
    def generate(topic: str, formula: str = "curiosity") -> str:
        template = AITitleGenerator.FORMULAS.get(formula, AITitleGenerator.FORMULAS["curiosity"])
        return template.format(topic=topic, alternative="the competition")

    @staticmethod
    def generate_batch(topic: str) -> Dict[str, str]:
        """Generate titles for all formulas."""
        return {k: v.format(topic=topic, alternative="the competition")
                for k, v in AITitleGenerator.FORMULAS.items()}


class PlatformComparator:
    """Compare Social Bridge vs OOTTO/Composio."""

    COMPARISON = {
        "Social Bridge": {
            "cost": "$0 (self-hosted)",
            "platforms": ["YouTube", "Instagram", "TikTok", "X/Twitter", "Facebook"],
            "mcp_integration": "✓ Claude Code native",
            "quota_control": "✓ You control your own quota",
            "privacy": "✓ Local-first, tokens never leave your device",
            "subscription": "None — forever free",
        },
        "OOTTO / Composio": {
            "cost": "$29-99/month",
            "platforms": ["Limited selection"],
            "mcp_integration": "✓ Available",
            "quota_control": "✗ They control quota",
            "privacy": "✗ Tokens stored on their servers",
            "subscription": "Monthly recurring",
        },
    }

    @staticmethod
    def render() -> None:
        print(f"\n{header('🏆 Social Bridge vs OOTTO/Composio')}")
        print(f"{DIM}{'=' * 80}{RESET}\n")
        for platform, features in PlatformComparator.COMPARISON.items():
            print(f"{subheader(platform)}")
            for k, v in features.items():
                print(f"  {bullet(f'{k}: {v}')}")
            print()

class RealAIAnalyzer:
    """Optional real AI analysis using user-provided OpenAI/Anthropic API key."""
    
    def __init__(self):
        self.key_file = Path("secrets/ai_provider.json")
        self.provider = None
        self.client = None
        
        if self.key_file.exists():
            try:
                data = json.loads(self.key_file.read_text(encoding="utf-8"))
                self.provider = data.get("provider")
                self.key = data.get("api_key")
                
                if self.provider == "openai" and self.key:
                    import openai
                    openai.api_key = self.key
                    self.client = openai.ChatCompletion
                    
                elif self.provider == "anthropic" and self.key:
                    import anthropic
                    self.client = anthropic.Anthropic(api_key=self.key)
            except Exception:
                pass
    
    def analyze_title_ai(self, title: str, platform: str = "youtube") -> Dict[str, any]:
        """Analyze title using real LLM if available, fallback to heuristics."""
        # Try real AI first
        if self.client and self.provider:
            try:
                if self.provider == "openai":
                    response = self.client.create(
                        model="gpt-3.5-turbo",
                        messages=[{"role": "user", "content": f"""Analyze this YouTube video title for SEO and click-through rate.

Title: "{title}"

Return a JSON with:
- "score": number 0-100 (SEO + CTR potential)
- "issues": array of strings (max 3 most important issues)
- "suggestions": array of strings (max 3 best improvements)

Only return valid JSON, no prose, no markdown, no explanation.
"""}]
                    )
                    result = json.loads(response.choices[0].message.content)
                    return {"ai_used": True, "score": result.get("score", 0), 
                            "issues": result.get("issues", []), 
                            "suggestions": result.get("suggestions", [])}
                
                elif self.provider == "anthropic":
                    response = self.client.messages.create(
                        model="claude-3-haiku-20240307",
                        max_tokens=300,
                        messages=[{"role": "user", "content": f"""Analyze this YouTube video title for SEO and click-through rate.

Title: "{title}"

Return a JSON with:
- "score": number 0-100 (SEO + CTR potential)
- "issues": array of strings (max 3 most important issues)  
- "suggestions": array of strings (max 3 best improvements)

Only return valid JSON, no prose, no markdown, no explanation.
"""}]
                    )
                    content = response.content[0].text
                    result = json.loads(content)
                    return {"ai_used": True, "score": result.get("score", 0),
                            "issues": result.get("issues", []), 
                            "suggestions": result.get("suggestions", [])}
            except Exception:
                pass  # Fallback to heuristics
        
        # Fallback to heuristic analysis
        from social_bridge.cli.ai_features import AISocialAnalyzer
        return {"ai_used": False, **AISocialAnalyzer.analyze_title(title, platform)}
    
    def suggest_title_ai(self, topic: str, platform: str = "youtube", count: int = 5) -> List[str]:
        """Generate title suggestions using real LLM if available."""
        if not self.client or not self.provider:
            from .ai_features import AITitleGenerator
            return AITitleGenerator.generate_batch(topic)[:count]
        
        try:
            if self.provider == "openai":
                response = self.client.create(
                    model="gpt-3.5-turbo",
                    messages=[{"role": "user", "content": f"""Generate {count} YouTube video titles about {topic}.

Return a JSON array of strings only, like:
["How to topic for beginners", "topic mistakes to avoid", "ultimate topic tutorial"]

No prose, no explanation, no JSON keys, no markdown.
"""}]
                )
                result = json.loads(response.choices[0].message.content)
                return result if isinstance(result, list) else result[:count]
                
            elif self.provider == "anthropic":
                response = self.client.messages.create(
                    model="claude-3-haiku-20240307",
                    max_tokens=500,
                    messages=[{"role": "user", "content": f"""Generate {count} YouTube video titles about {topic}.

Return a JSON array of strings only, like:
["How to topic for beginners", "topic mistakes to avoid", "ultimate topic tutorial"]

No prose, no explanation, no JSON keys, no markdown.
"""}]
                )
                content = response.content[0].text
                result = json.loads(content)
                return result if isinstance(result, list) else result[:count]
        except Exception:
            from .ai_features import AITitleGenerator
            return AITitleGenerator.generate_batch(topic)[:count]

