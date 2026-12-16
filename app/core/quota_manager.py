"""
SYNAPES ACCESS MANAGER (100% FREE UNLIMITED ACCESS MODE)
Cấp quyền truy cập miễn phí 100% toàn bộ tính năng cho mọi người dùng, không giới hạn lượt quét và không thu phí.
"""

from typing import Dict, Any

FREE_TIER_NAME = "Miễn phí 100% (Toàn bộ tính năng)"
FULL_ACCESS_TIER = 3


class QuotaManager:
    """Cung cấp trạng thái truy cập toàn phần miễn phí (không lưu trữ hay giới hạn IP)."""

    def get_quota_status(self, ip: str = "127.0.0.1") -> Dict[str, Any]:
        return {
            "ip": ip,
            "free_used": 0,
            "free_remaining": 999999,
            "paid_tier": FULL_ACCESS_TIER,
            "paid_credits": 999999,
            "paid_expires_at": 0,
            "last_tx_id": "",
            "active_tier": FULL_ACCESS_TIER,
            "can_scan": True,
            "unlimited": True,
            "tier_name": FREE_TIER_NAME,
        }

    def consume_scan(self, ip: str = "127.0.0.1") -> Dict[str, Any]:
        status = self.get_quota_status(ip)
        return {
            "allowed": True,
            "tier_used": FULL_ACCESS_TIER,
            "type": "FREE_UNLIMITED",
            "credits_remaining": 999999,
            "quota": status,
        }

    def _get_tier_label(self, tier: int = FULL_ACCESS_TIER) -> str:
        return FREE_TIER_NAME


quota_manager = QuotaManager()
