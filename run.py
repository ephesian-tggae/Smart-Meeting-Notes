#!/usr/bin/env python3
"""
Simple script to run the Smart Meeting Notes Generator server
"""
import uvicorn
import sys
from pathlib import Path

# Add server directory to path
server_dir = Path(__file__).parent / "server"
sys.path.insert(0, str(server_dir.parent))

if __name__ == "__main__":
    print("=" * 50)
    print("Starting Smart Meeting Notes Generator...")
    print("=" * 50)
    print("Server will be available at: http://localhost:8004")
    print("API docs available at: http://localhost:8004/docs")
    print("=" * 50)
    print("Press CTRL+C to stop the server")
    print("=" * 50)

    uvicorn.run(
        "server.main:app",
        host="0.0.0.0",
        port=8004,
        log_level="info",
        reload=True
    )
