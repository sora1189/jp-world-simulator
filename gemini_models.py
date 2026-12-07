import os
import json
from jp_core.gemini import list_models
if __name__ == '__main__':
    key = os.environ.get('GEMINI_API_KEY')
    if not key:
        raise SystemExit('Set GEMINI_API_KEY locally first.')
    try:
        print(json.dumps(list_models(key), ensure_ascii=False, indent=2))
    except Exception as exc:
        raise SystemExit('Model listing failed: '+type(exc).__name__) from None
