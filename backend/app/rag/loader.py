from langchain_community.document_loaders import PyPDFLoader
from pathlib import Path

# Détermine la racine du projet
BASE_DIR = Path(__file__).resolve().parents[3]  # remonte 3 niveaux: app/rag/loader.py → backend/

def load_contract(relative_path: str):
    path = BASE_DIR / relative_path
    if not path.exists():
        raise FileNotFoundError(f"Le fichier PDF n'existe pas: {path}")
    loader = PyPDFLoader(str(path))
    return loader.load()
