import sys
import uvicorn
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

if __name__ == "__main__":
    print("==================================================================")
    print("  Starting Study Assistant (Grounded in Your Docs Only)")
    print("  Open your browser at: http://127.0.0.1:8000")
    print("==================================================================")
    uvicorn.run("backend.app:app", host="127.0.0.1", port=8000, reload=True)
