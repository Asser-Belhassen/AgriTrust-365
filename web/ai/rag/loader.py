from langchain_community.document_loaders import PyPDFLoader
from pathlib import Path

# Racine du projet (FINAL/)
BASE_DIR = Path(__file__).resolve().parents[3] 

def load_contract(relative_path: str):
    # Si le chemin est déjà absolu
    path = Path(relative_path)
    if not path.is_absolute():
        path = BASE_DIR / relative_path
        
    if not path.exists():
        raise FileNotFoundError(f"Le fichier PDF n'existe pas: {path}")
    loader = PyPDFLoader(str(path))
    return loader.load()
