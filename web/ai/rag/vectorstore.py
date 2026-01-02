"""
PHASE 6: Enhanced RAG Vector Store with Rich Metadata
======================================================
Maintains backward compatibility while adding enhanced
metadata for source citations.
"""

from langchain_community.vectorstores import FAISS
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_core.documents import Document
import os
import re
from typing import List, Dict, Optional


def build_vectorstore(docs):
    """
    Build vector store with automatic embeddings selection.
    Backward compatible with original function.
    
    Args:
        docs: List of LangChain documents
        
    Returns:
        FAISS vector store
    """
    api_key = os.environ.get("OPENAI_API_KEY")
    api_base = os.environ.get("OPENAI_API_BASE")
    
    # Logic to decide if we use Remote or Local Embeddings
    should_use_remote = False
    if api_key and "ollama" not in api_key.lower():
        should_use_remote = True

    if should_use_remote:
        try:
            from langchain_openai import OpenAIEmbeddings
            model_name = os.environ.get("OPENAI_EMBEDDING_MODEL_NAME", "text-embedding-ada-002")
            
            print(f"[RAG] Using Remote Embeddings ({model_name})")
            embeddings = OpenAIEmbeddings(
                model=model_name,
                api_key=api_key,
                base_url=api_base
            )
            return FAISS.from_documents(docs, embeddings)
        except ImportError:
             print("[RAG Warning] langchain_openai not installed. Falling back to local.")
        except Exception as e:
             print(f"[RAG Error] Error initializing OpenAI Embeddings: {e}. Falling back to local.")

    # Fallback to Local HuggingFace
    print("[RAG] Using Local HuggingFace Embeddings")
    embeddings = HuggingFaceEmbeddings(
        model_name="sentence-transformers/all-MiniLM-L6-v2",
        encode_kwargs={"normalize_embeddings": True}
    )
    return FAISS.from_documents(docs, embeddings)


def build_vectorstore_with_metadata(raw_docs: List, document_version: str = "default"):
    """
    PHASE 6: Build vector store with enhanced metadata for source citations.
    
    Args:
        raw_docs: List of raw LangChain documents from PDF loader
        document_version: Version label for this document
        
    Returns:
        FAISS vector store with rich metadata
    """
    # Article detection patterns
    ARTICLE_PATTERNS = [
        r'Article\s+(\d+(?:\.\d+)?)',
        r'ARTICLE\s+(\d+(?:\.\d+)?)',
        r'Art\.\s*(\d+(?:\.\d+)?)',
        r'Section\s+(\d+(?:\.\d+)?)',
    ]
    
    enhanced_docs = []
    
    for doc in raw_docs:
        # Extract original metadata
        original_meta = doc.metadata.copy()
        
        # Get page number (1-indexed)
        page_num = original_meta.get("page", 0) + 1
        
        # Try to extract document name
        source = original_meta.get("source", "unknown")
        doc_name = source.split("/")[-1].split("\\")[-1].replace(".pdf", "")
        
        # Detect article in content
        content = doc.page_content
        article_num = None
        for pattern in ARTICLE_PATTERNS:
            match = re.search(pattern, content)
            if match:
                article_num = f"Article {match.group(1)}"
                break
        
        # Detect section title (lines in CAPS)
        section_title = None
        lines = content.split("\n")
        for line in lines[:3]:
            stripped = line.strip()
            if stripped.isupper() and 5 < len(stripped) < 80:
                section_title = stripped
                break
        
        # Build enhanced metadata
        enhanced_meta = {
            **original_meta,
            "page_number": page_num,
            "document_name": doc_name,
            "document_version": document_version,
            "article_number": article_num,
            "section_title": section_title,
        }
        
        enhanced_docs.append(Document(
            page_content=content,
            metadata=enhanced_meta
        ))
    
    print(f"[RAG] Building vectorstore with {len(enhanced_docs)} enhanced documents")
    
    return build_vectorstore(enhanced_docs)


def get_embeddings():
    """Get the appropriate embeddings model."""
    api_key = os.environ.get("OPENAI_API_KEY")
    api_base = os.environ.get("OPENAI_API_BASE")
    
    if api_key and "ollama" not in api_key.lower():
        try:
            from langchain_openai import OpenAIEmbeddings
            model_name = os.environ.get("OPENAI_EMBEDDING_MODEL_NAME", "text-embedding-ada-002")
            return OpenAIEmbeddings(
                model=model_name,
                api_key=api_key,
                base_url=api_base
            )
        except:
            pass
    
    return HuggingFaceEmbeddings(
        model_name="sentence-transformers/all-MiniLM-L6-v2",
        encode_kwargs={"normalize_embeddings": True}
    )


class MultiVersionVectorStore:
    """
    PHASE 6: Manages multiple contract versions for comparison.
    """
    
    def __init__(self):
        self.versions: Dict[str, FAISS] = {}
        self.embeddings = get_embeddings()
    
    def add_version(self, version_label: str, docs: List):
        """
        Add a contract version to the store.
        
        Args:
            version_label: Version identifier (e.g., "2024", "2025")
            docs: List of LangChain documents
        """
        # Enhance metadata with version info
        enhanced_docs = []
        for doc in docs:
            enhanced_meta = doc.metadata.copy()
            enhanced_meta["document_version"] = version_label
            enhanced_docs.append(Document(
                page_content=doc.page_content,
                metadata=enhanced_meta
            ))
        
        self.versions[version_label] = FAISS.from_documents(enhanced_docs, self.embeddings)
        print(f"[MultiVersion] Added version '{version_label}' with {len(enhanced_docs)} chunks")
    
    def get_version(self, version_label: str) -> Optional[FAISS]:
        """Get a specific version's vector store."""
        return self.versions.get(version_label)
    
    def search_version(self, version_label: str, query: str, k: int = 3) -> List:
        """Search within a specific version."""
        store = self.versions.get(version_label)
        if store:
            return store.similarity_search(query, k=k)
        return []
    
    def search_all_versions(self, query: str, k_per_version: int = 2) -> Dict[str, List]:
        """Search across all versions."""
        results = {}
        for version, store in self.versions.items():
            results[version] = store.similarity_search(query, k=k_per_version)
        return results
    
    def list_versions(self) -> List[str]:
        """List all loaded versions."""
        return list(self.versions.keys())


# Singleton for multi-version storage
_multi_version_store: Optional[MultiVersionVectorStore] = None


def get_multi_version_store() -> MultiVersionVectorStore:
    """Get or create the multi-version store singleton."""
    global _multi_version_store
    if _multi_version_store is None:
        _multi_version_store = MultiVersionVectorStore()
    return _multi_version_store
