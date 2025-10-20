#!/usr/bin/env python3
"""
Stash Plugin: Subtitle Generator Proxy
Provides GraphQL endpoint to trigger subtitle generation without CORS issues
"""

import json
import sys
import requests

def trigger_subtitle_generation(scene_id):
    """Trigger subtitle generation via API"""
    try:
        api_url = f"http://localhost:5000/scene/{scene_id}?language=en&model=base"
        response = requests.get(api_url, timeout=5)
        result = response.json()

        return {
            "success": result.get("success", False),
            "message": result.get("message", "Unknown"),
            "queued": result.get("queued", False)
        }
    except Exception as e:
        return {
            "success": False,
            "message": str(e),
            "queued": False
        }

def main():
    input_data = json.loads(sys.stdin.read())

    scene_id = input_data.get("args", {}).get("scene_id")

    if not scene_id:
        print(json.dumps({"error": "scene_id required"}))
        return

    result = trigger_subtitle_generation(scene_id)
    print(json.dumps(result))

if __name__ == "__main__":
    main()
