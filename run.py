#!/usr/bin/env python3
"""
Simple script to run the Smart Meeting Notes Generator server
"""
import uvicorn
import sys
import os
from pathlib import Path

# Add server directory to path
server_dir = Path(__file__).parent / "server"
sys.path.insert(0, str(server_dir.parent))

if __name__ == "__main__":
    # Check if we should enable reload (set ENABLE_RELOAD=true to enable)
    # Disabled by default to avoid constant reloading from venv changes
    enable_reload = os.getenv("ENABLE_RELOAD", "false").lower() == "true"

    print("=" * 50)
    print("Starting Smart Meeting Notes Generator...")
    print("=" * 50)
    print("Server will be available at: http://localhost:8004")
    print("API docs available at: http://localhost:8004/docs")
    if enable_reload:
        print("Auto-reload: ENABLED")
    else:
        print("Auto-reload: DISABLED (set ENABLE_RELOAD=true to enable)")
    print("=" * 50)
    print("Press CTRL+C to stop the server")
    print("=" * 50)

    config = {
        "app": "server.main:app",
        "host": "0.0.0.0",
        "port": 8004,
        "log_level": "info",
    }

    if enable_reload:
        # Only watch server and client directories, exclude venv
        config["reload"] = True
        config["reload_dirs"] = [
            str(Path(__file__).parent / "server"),
            str(Path(__file__).parent / "client")
        ]
        config["reload_excludes"] = [
            "**/venv/**",
            "**/__pycache__/**",
            "**/*.pyc",
            "**/.git/**",
            "**/.DS_Store",
            "**/node_modules/**"
        ]

    uvicorn.run(**config)
