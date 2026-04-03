import asyncio
import sys
from pathlib import Path

# Allow imports from config/ and other local modules
sys.path.insert(0, str(Path(__file__).parent))

from agent import get_agent


async def main():
    result = await get_agent().run()
    print(result["response"])


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
