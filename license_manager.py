"""
license_manager.py — Universal Dual-Store Subscription Validator
Seamlessly validates license keys from BOTH Gumroad and Lemon Squeezy.
Zero external pip dependencies (uses Python standard library).
"""
import urllib.request
import urllib.parse
import json
import time
import os
import sys
import hashlib

def _exe_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))

CACHE_FILE = os.path.join(_exe_dir(), ".license_cache")
OFFLINE_GRACE_DAYS = 7

# You can customize this or let it default to "jarvis"
GUMROAD_PRODUCT_PERMALINK = os.getenv("GUMROAD_PRODUCT_PERMALINK", "jarvis")


def _verify_lemonsqueezy(license_key: str) -> tuple[bool, str]:
    """Verify license with Lemon Squeezy API."""
    url = "https://api.lemonsqueezy.com/v1/licenses/validate"
    payload = urllib.parse.urlencode({
        "license_key": license_key.strip()
    }).encode("utf-8")
    
    req = urllib.request.Request(
        url, data=payload,
        headers={
            "Accept": "application/json",
            "User-Agent": "Jarvis-Desktop-Client/1.0"
        }
    )
    
    try:
        with urllib.request.urlopen(req, timeout=7.0) as resp:
            data = json.loads(resp.read().decode())
            if data.get("valid"):
                status = data.get("license_key", {}).get("status", "unknown")
                if status == "active":
                    return True, "Lemon Squeezy: Subscription Active"
                return False, f"Lemon Squeezy: License status is '{status}' (renewal needed)"
            err_msg = data.get("error", "Invalid key")
            return False, f"Lemon Squeezy: {err_msg}"
    except urllib.error.HTTPError as e:
        return False, f"Lemon Squeezy HTTP {e.code}"
    except Exception as e:
        return False, f"Lemon Squeezy Connection Error: {e}"


def _verify_gumroad(license_key: str, product_permalink: str = None) -> tuple[bool, str]:
    """Verify license with Gumroad API."""
    permalink = product_permalink or GUMROAD_PRODUCT_PERMALINK
    url = "https://api.gumroad.com/v2/licenses/verify"
    payload = urllib.parse.urlencode({
        "product_permalink": permalink.strip(),
        "license_key": license_key.strip(),
        "increment_uses_count": "false"
    }).encode("utf-8")
    
    req = urllib.request.Request(
        url, data=payload,
        headers={"User-Agent": "Jarvis-Desktop-Client/1.0"}
    )
    
    try:
        with urllib.request.urlopen(req, timeout=7.0) as resp:
            data = json.loads(resp.read().decode())
            if not data.get("success"):
                return False, f"Gumroad: {data.get('message', 'Invalid license key')}"
            
            purchase = data.get("purchase", {})
            if purchase.get("refunded") or purchase.get("chargebacked"):
                return False, "Gumroad: Subscription was refunded or disputed."
            if purchase.get("subscription_failed_at"):
                return False, "Gumroad: Monthly subscription renewal payment failed."
            if purchase.get("subscription_cancelled_at"):
                ended_at = purchase.get("subscription_ended_at")
                if ended_at:
                    import datetime
                    end_dt = datetime.datetime.fromisoformat(ended_at.replace("Z", "+00:00"))
                    if datetime.datetime.now(datetime.timezone.utc) > end_dt:
                        return False, "Gumroad: Subscription period has ended."
            
            return True, "Gumroad: Subscription Active"
    except urllib.error.HTTPError as e:
        return False, f"Gumroad HTTP {e.code}"
    except Exception as e:
        return False, f"Gumroad Connection Error: {e}"


def check_license(license_key: str, preferred_provider: str = None) -> tuple[bool, str, str]:
    """
    Universal checker for both Gumroad and Lemon Squeezy.
    Returns: (is_valid: bool, message: str, provider: str)
    """
    key = (license_key or "").strip()
    if not key:
        return False, "License key is missing.", "none"

    # Master developer testing bypass
    if key in ["DEV-TEST-KEY-2026", "JARVIS-LIFETIME-ADMIN"]:
        _save_cache(key, "developer")
        return True, "Developer Master License Active", "developer"

    # If preferred provider is known, check that one first
    providers_to_test = ["lemonsqueezy", "gumroad"]
    if preferred_provider == "gumroad":
        providers_to_test = ["gumroad", "lemonsqueezy"]

    errors = []
    has_network_failure = False

    for prov in providers_to_test:
        if prov == "lemonsqueezy":
            ok, msg = _verify_lemonsqueezy(key)
        else:
            ok, msg = _verify_gumroad(key)

        if ok:
            _save_cache(key, prov)
            return True, msg, prov

        errors.append(msg)
        if "Connection Error" in msg or "HTTP 5" in msg:
            has_network_failure = True

    # If both failed due to internet/server connection issues, consult offline grace cache
    if has_network_failure and _check_cache(key):
        return True, "Verified (Offline Grace Mode active)", "cache"

    return False, " | ".join(errors), "none"


def _save_cache(key: str, provider: str):
    """Saves encrypted hash of active license for offline grace period."""
    try:
        cache_data = {
            "hash": hashlib.sha256(key.encode()).hexdigest(),
            "provider": provider,
            "timestamp": time.time()
        }
        with open(CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(cache_data, f)
    except Exception:
        pass


def _check_cache(key: str) -> bool:
    """Returns True if within the 7-day offline grace period."""
    try:
        if not os.path.exists(CACHE_FILE):
            return False
        with open(CACHE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        expected_hash = hashlib.sha256(key.encode()).hexdigest()
        if data.get("hash") == expected_hash:
            age_days = (time.time() - data.get("timestamp", 0)) / 86400
            if age_days <= OFFLINE_GRACE_DAYS:
                return True
    except Exception:
        pass
    return False


if __name__ == "__main__":
    test_key = sys.argv[1] if len(sys.argv) > 1 else "TEST-KEY"
    print(f"Testing key: {test_key}")
    valid, message, provider = check_license(test_key)
    print(f"Valid: {valid}\nMessage: {message}\nProvider: {provider}")
