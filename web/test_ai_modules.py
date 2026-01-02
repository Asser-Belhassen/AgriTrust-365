import sys
from pathlib import Path
import os
from dotenv import load_dotenv

load_dotenv()

# Add project root to sys.path
ROOT_DIR = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT_DIR))
sys.path.append(str(Path(__file__).parent))

print("Testing imports...")
try:
    from ai.core.llm import llm
    print("✅ LLM imported")
    print(f"LLM type: {type(llm)}")
except Exception as e:
    print(f"❌ LLM import failed: {e}")

try:
    from ai.rag.vectorstore import build_vectorstore
    print("✅ vectorstore imported")
except Exception as e:
    print(f"❌ vectorstore import failed: {e}")

try:
    from ai.agents.contract_agent import contract_agent
    print("✅ contract_agent imported")
except Exception as e:
    print(f"❌ contract_agent import failed: {e}")

print("Testing LLM invocation...")
try:
    from ai.core.llm import llm
    res = llm.invoke("Hi")
    print(f"✅ LLM response: {res}")
except Exception as e:
    print(f"❌ LLM invocation failed: {e}")
