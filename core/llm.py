import json
import time
import urllib.error
import urllib.request
from .config import get_api_key_and_model


def generate_text(prompt: str, temperature: float = 0.2, preferred_model: str = "") -> tuple[str, str]:
    """Direct resilient Gemini API call with automatic model failover and retries."""
    api_key, default_model = get_api_key_and_model()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY not found. Run `nova setup` first.")

    models = []
    for m in (preferred_model, default_model, "gemini-2.5-flash", "gemini-2.5-flash-lite"):
        if m and m not in models:
            models.append(m)

    last_err = None
    for model in models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        payload = json.dumps(
            {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": temperature},
            }
        ).encode("utf-8")

        for attempt in range(3):
            req = urllib.request.Request(
                url, data=payload, headers={"Content-Type": "application/json"}, method="POST"
            )
            try:
                with urllib.request.urlopen(req, timeout=90) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                cands = data.get("candidates") or []
                if cands:
                    parts = cands[0].get("content", {}).get("parts", [])
                    texts = [p["text"] for p in parts if p.get("text") and not p.get("thought")]
                    text = "\n".join(texts).strip()
                    if text:
                        return text, model
            except urllib.error.HTTPError as e:
                body = e.read().decode("utf-8", errors="ignore")
                last_err = f"HTTP {e.code} ({model}): {body[:180]}"
                if e.code == 404:
                    break
                if e.code in (429, 500, 503, 504):
                    time.sleep(2 * (attempt + 1))
                    continue
                raise RuntimeError(last_err)
            except Exception as e:
                last_err = f"{model}: {e}"
                time.sleep(2)
    raise RuntimeError(f"Gemini API failed: {last_err}")
