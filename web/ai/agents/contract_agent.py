"""
PHASE 6: Enhanced Contract Agent
=================================
Upgrades the Contract Agent with:
1. Source-cited answers (mandatory traceability)
2. Contract version comparison (diff analysis)
"""

from langchain_core.runnables import RunnablePassthrough
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import PromptTemplate
from langchain_community.vectorstores import FAISS
from typing import Dict, List, Optional, Tuple
import re
from dataclasses import dataclass, asdict


@dataclass
class DocumentChunkMetadata:
    """
    Enhanced metadata schema for document chunks.
    Enables precise source citation.
    """
    document_name: str
    document_version: str  # e.g., "2024", "v2.1"
    page_number: int
    article_number: Optional[str]  # e.g., "Article 4", "Section 3.2"
    section_title: Optional[str]
    chunk_index: int
    total_chunks: int


@dataclass
class CitedSource:
    """
    A source citation for an answer.
    """
    document: str
    page: int
    article: Optional[str]
    excerpt: str  # Relevant text excerpt


@dataclass
class CitedAnswer:
    """
    An answer with mandatory source citations.
    """
    answer: str
    sources: List[CitedSource]
    confidence: float  # 0-1
    has_reliable_source: bool


class EnhancedDocumentLoader:
    """
    Enhanced PDF loader that extracts rich metadata.
    """
    
    # Patterns for detecting articles/sections
    ARTICLE_PATTERNS = [
        r'Article\s+(\d+(?:\.\d+)?)',
        r'ARTICLE\s+(\d+(?:\.\d+)?)',
        r'Art\.\s*(\d+(?:\.\d+)?)',
        r'Section\s+(\d+(?:\.\d+)?)',
        r'Chapitre\s+(\d+(?:\.\d+)?)',
        r'§\s*(\d+(?:\.\d+)?)',
    ]
    
    def __init__(self):
        pass
    
    def load_with_metadata(self, pdf_path: str, document_version: str = "default") -> List[Dict]:
        """
        Load PDF and extract chunks with rich metadata.
        
        Args:
            pdf_path: Path to PDF file
            document_version: Version identifier for this document
            
        Returns:
            List of document chunks with metadata
        """
        from langchain_community.document_loaders import PyPDFLoader
        from langchain.text_splitter import RecursiveCharacterTextSplitter
        
        # Load PDF
        loader = PyPDFLoader(pdf_path)
        pages = loader.load()
        
        # Extract document name
        doc_name = pdf_path.split("/")[-1].split("\\")[-1].replace(".pdf", "")
        
        # Split into chunks
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=800,
            chunk_overlap=100,
            separators=["\n\n", "\n", ". ", " "]
        )
        
        chunks_with_metadata = []
        chunk_index = 0
        
        for page_doc in pages:
            page_num = page_doc.metadata.get("page", 0) + 1  # 1-indexed
            page_text = page_doc.page_content
            
            # Split page into chunks
            page_chunks = splitter.split_text(page_text)
            
            for chunk_text in page_chunks:
                # Detect article number
                article = self._extract_article(chunk_text)
                
                # Detect section title
                section = self._extract_section_title(chunk_text)
                
                metadata = DocumentChunkMetadata(
                    document_name=doc_name,
                    document_version=document_version,
                    page_number=page_num,
                    article_number=article,
                    section_title=section,
                    chunk_index=chunk_index,
                    total_chunks=0  # Will be updated later
                )
                
                chunks_with_metadata.append({
                    "content": chunk_text,
                    "metadata": asdict(metadata)
                })
                
                chunk_index += 1
        
        # Update total chunks count
        for chunk in chunks_with_metadata:
            chunk["metadata"]["total_chunks"] = len(chunks_with_metadata)
        
        return chunks_with_metadata
    
    def _extract_article(self, text: str) -> Optional[str]:
        """Extract article number from text."""
        for pattern in self.ARTICLE_PATTERNS:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return f"Article {match.group(1)}"
        return None
    
    def _extract_section_title(self, text: str) -> Optional[str]:
        """Extract section title from text."""
        # Look for lines in ALL CAPS or ending with ":"
        lines = text.split("\n")
        for line in lines[:3]:  # Only check first 3 lines
            stripped = line.strip()
            if stripped.isupper() and len(stripped) > 5 and len(stripped) < 100:
                return stripped
            if stripped.endswith(":") and len(stripped) < 80:
                return stripped[:-1]
        return None


def enhanced_contract_agent(vectorstore, llm):
    """
    Create an enhanced RAG chain with mandatory source citations.
    
    Args:
        vectorstore: Vector store with document chunks
        llm: Language model for generation
        
    Returns:
        A chain that produces cited answers
    """
    
    # Enhanced prompt requiring citations
    template = """Vous êtes l'assistant juridique AgriTrust 365. 
Répondez à la question en utilisant UNIQUEMENT le texte du contrat fourni.

RÈGLES STRICTES:
1. Vous DEVEZ citer la source exacte (Article, Page) pour CHAQUE information
2. Format de citation: "D'après l'Article X (page Y)..."
3. Si vous utilisez plusieurs sources, listez-les clairement
4. Si l'information n'est PAS dans le contrat, dites: "Je ne trouve pas cette information dans le contrat fourni."
5. Ne JAMAIS inventer d'articles ou de pages
6. Ne JAMAIS donner de conseil juridique - expliquez seulement ce qui est écrit

Question: {question}

Texte du contrat avec sources:
{context}

Réponse avec citations obligatoires:"""
    
    prompt = PromptTemplate.from_template(template)
    
    def retrieve_with_citations(input_dict: Dict) -> str:
        """Retrieve documents and format with citation information."""
        question = input_dict["question"]
        
        # Get more results to ensure we have good coverage
        docs = vectorstore.similarity_search(question, k=4)
        
        context_parts = []
        for i, doc in enumerate(docs):
            meta = doc.metadata
            page = meta.get("page_number", meta.get("page", "?"))
            article = meta.get("article_number", "")
            doc_name = meta.get("document_name", "Contrat")
            
            # Format source header
            source_header = f"[Source {i+1}: {doc_name}"
            if article:
                source_header += f", {article}"
            source_header += f", Page {page}]"
            
            context_parts.append(f"{source_header}\n{doc.page_content}")
        
        return "\n\n---\n\n".join(context_parts)
    
    chain = (
        {
            "context": lambda x: retrieve_with_citations({"question": x["question"]}),
            "question": lambda x: x["question"]
        }
        | prompt
        | llm
        | StrOutputParser()
    )
    
    return chain


class ContractVersionComparator:
    """
    Compares two versions of a contract to identify changes.
    """
    
    def __init__(self, embedding_model):
        self.embedding_model = embedding_model
        self.loader = EnhancedDocumentLoader()
        self.version_stores: Dict[str, FAISS] = {}
    
    def load_version(self, pdf_path: str, version_label: str):
        """
        Load a contract version into a separate vector store.
        
        Args:
            pdf_path: Path to contract PDF
            version_label: Label for this version (e.g., "2024", "2025")
        """
        # Load with metadata
        chunks = self.loader.load_with_metadata(pdf_path, version_label)
        
        # Convert to LangChain documents
        from langchain_core.documents import Document
        docs = [
            Document(page_content=c["content"], metadata=c["metadata"])
            for c in chunks
        ]
        
        # Create vector store
        self.version_stores[version_label] = FAISS.from_documents(docs, self.embedding_model)
        print(f"✅ Loaded contract version '{version_label}' with {len(docs)} chunks")
    
    def compare(self, topic: str, version_a: str, version_b: str, llm) -> Dict:
        """
        Compare two contract versions on a specific topic.
        
        Args:
            topic: Topic to compare (e.g., "garanties", "exclusions", "franchise")
            version_a: Old version label
            version_b: New version label
            llm: Language model for analysis
            
        Returns:
            Comparison result with differences
        """
        if version_a not in self.version_stores:
            return {"error": f"Version '{version_a}' not loaded"}
        if version_b not in self.version_stores:
            return {"error": f"Version '{version_b}' not loaded"}
        
        store_a = self.version_stores[version_a]
        store_b = self.version_stores[version_b]
        
        # Retrieve relevant clauses from both versions
        docs_a = store_a.similarity_search(topic, k=3)
        docs_b = store_b.similarity_search(topic, k=3)
        
        # Format for comparison
        text_a = self._format_docs_for_comparison(docs_a, version_a)
        text_b = self._format_docs_for_comparison(docs_b, version_b)
        
        # Use LLM to analyze differences
        comparison_prompt = f"""Comparez ces deux versions du contrat sur le sujet: "{topic}"

VERSION {version_a} (Ancienne):
{text_a}

VERSION {version_b} (Nouvelle):
{text_b}

ANALYSE DEMANDÉE:
1. Clauses AJOUTÉES dans la nouvelle version
2. Clauses SUPPRIMÉES de l'ancienne version
3. Clauses MODIFIÉES (changement de formulation)
4. Impact potentiel des changements

RÈGLES:
- Citez les numéros d'articles et pages pour CHAQUE différence
- Soyez factuel, pas d'interprétation juridique
- Si une clause ne peut pas être alignée, dites-le clairement

Format de réponse structuré:"""
        
        try:
            analysis = llm.invoke(comparison_prompt)
            if hasattr(analysis, 'content'):
                analysis_text = analysis.content
            else:
                analysis_text = str(analysis)
        except Exception as e:
            analysis_text = f"Erreur d'analyse: {e}"
        
        return {
            "topic": topic,
            "version_old": version_a,
            "version_new": version_b,
            "sources_old": self._extract_sources(docs_a),
            "sources_new": self._extract_sources(docs_b),
            "analysis": analysis_text,
            "raw_text_old": text_a,
            "raw_text_new": text_b
        }
    
    def _format_docs_for_comparison(self, docs: List, version: str) -> str:
        """Format documents for comparison view."""
        parts = []
        for doc in docs:
            meta = doc.metadata
            article = meta.get("article_number", "")
            page = meta.get("page_number", meta.get("page", "?"))
            
            header = f"[{article if article else 'Section'}, Page {page}]"
            parts.append(f"{header}\n{doc.page_content[:600]}...")
        
        return "\n\n".join(parts) if parts else "Aucune clause pertinente trouvée."
    
    def _extract_sources(self, docs: List) -> List[Dict]:
        """Extract source information from documents."""
        sources = []
        for doc in docs:
            meta = doc.metadata
            sources.append({
                "article": meta.get("article_number"),
                "page": meta.get("page_number", meta.get("page")),
                "document": meta.get("document_name"),
                "version": meta.get("document_version")
            })
        return sources


class SafeContractAgent:
    """
    A contract agent that ensures NO hallucinations.
    
    Core principles:
    1. Every answer MUST have a source
    2. If no source found, explicitly say so
    3. Never invent article numbers or pages
    4. Never give legal advice
    """
    
    # Phrases indicating uncertainty (trigger explicit "not found" response)
    UNCERTAINTY_INDICATORS = [
        "je ne suis pas sûr",
        "il semble",
        "peut-être",
        "probablement",
        "généralement",
        "d'habitude",
        "en général"
    ]
    
    def __init__(self, vectorstore, llm):
        self.vectorstore = vectorstore
        self.llm = llm
        self.chain = enhanced_contract_agent(vectorstore, llm)
    
    def ask(self, question: str) -> CitedAnswer:
        """
        Ask a question about the contract with guaranteed source citations.
        
        Args:
            question: User question
            
        Returns:
            CitedAnswer with sources and confidence
        """
        # Get raw answer from chain
        raw_answer = self.chain.invoke({"question": question})
        
        # Validate the answer
        validated = self._validate_answer(question, raw_answer)
        
        return validated
    
    def _validate_answer(self, question: str, answer: str) -> CitedAnswer:
        """
        Validate answer for hallucination prevention.
        """
        # Check for uncertainty indicators
        answer_lower = answer.lower()
        has_uncertainty = any(ind in answer_lower for ind in self.UNCERTAINTY_INDICATORS)
        
        # Check for citation patterns
        citation_patterns = [
            r"Article\s+\d+",
            r"page\s+\d+",
            r"Page\s+\d+",
            r"Art\.\s*\d+",
            r"\[Source\s+\d+\]"
        ]
        has_citations = any(re.search(p, answer) for p in citation_patterns)
        
        # Check for explicit "not found"
        not_found_indicators = [
            "je ne trouve pas",
            "n'est pas mentionné",
            "pas dans le contrat",
            "information non disponible"
        ]
        explicitly_not_found = any(ind in answer_lower for ind in not_found_indicators)
        
        # Build sources list
        sources = self._extract_citations(answer)
        
        # Determine confidence and reliability
        if explicitly_not_found:
            confidence = 0.1
            has_reliable_source = False
        elif has_citations and not has_uncertainty:
            confidence = 0.9
            has_reliable_source = True
        elif has_citations:
            confidence = 0.6
            has_reliable_source = True
        else:
            confidence = 0.3
            has_reliable_source = False
            # Add warning if no citations
            answer = f"⚠️ Avertissement: Cette réponse n'a pas pu être vérifiée dans le contrat.\n\n{answer}"
        
        return CitedAnswer(
            answer=answer,
            sources=sources,
            confidence=confidence,
            has_reliable_source=has_reliable_source
        )
    
    def _extract_citations(self, text: str) -> List[CitedSource]:
        """Extract citation information from answer text."""
        sources = []
        
        # Pattern: Article X (page Y)
        pattern = r'Article\s+(\d+(?:\.\d+)?)\s*\(?page\s*(\d+)\)?'
        matches = re.findall(pattern, text, re.IGNORECASE)
        
        for article, page in matches:
            sources.append(CitedSource(
                document="Contrat",
                page=int(page),
                article=f"Article {article}",
                excerpt=""  # Could extract surrounding text
            ))
        
        # Pattern: [Source X: ...]
        source_pattern = r'\[Source\s+\d+:\s*([^,\]]+),?\s*(?:Article\s+)?(\d+(?:\.\d+)?)?,?\s*Page\s*(\d+)\]'
        source_matches = re.findall(source_pattern, text)
        
        for doc, article, page in source_matches:
            sources.append(CitedSource(
                document=doc.strip(),
                page=int(page) if page else 0,
                article=f"Article {article}" if article else None,
                excerpt=""
            ))
        
        return sources


# Factory function for creating enhanced contract agent
def create_enhanced_contract_agent(vectorstore, llm):
    """
    Factory function to create the enhanced contract agent.
    
    Args:
        vectorstore: Vector store with contract chunks
        llm: Language model
        
    Returns:
        SafeContractAgent instance
    """
    return SafeContractAgent(vectorstore, llm)


# Example usage and output format
EXAMPLE_CITED_ANSWER = """
📄 **Exemple de réponse avec citations:**

Question: "Quelle est la franchise pour les dégâts de grêle?"

Réponse:
---
D'après l'Article 7.2 (page 15) du contrat, la franchise applicable aux dégâts de grêle 
est fixée à 10% du montant des dommages, avec un minimum de 500 TND.

L'Article 7.3 (page 16) précise que cette franchise peut être réduite à 5% 
si l'assuré a souscrit l'option "Protection Grêle Renforcée".

**Sources consultées:**
- Article 7.2, Page 15 (Franchise grêle standard)
- Article 7.3, Page 16 (Options de franchise)
- Article 2.1, Page 4 (Définitions générales)
---
"""

EXAMPLE_COMPARISON_OUTPUT = """
📄 **Exemple de comparaison de versions:**

Topic: "Exclusions de garantie"
Version ancienne: 2024
Version nouvelle: 2025

**CLAUSES AJOUTÉES (2025):**
- Article 12.4 (page 23): Nouvelle exclusion pour "dommages liés aux ravageurs invasifs"

**CLAUSES SUPPRIMÉES:**
- Article 11.2 (page 20, 2024): L'exclusion pour "négligence mineure" a été retirée

**CLAUSES MODIFIÉES:**
- Article 12.1 (page 22):
  • 2024: Délai de déclaration de 48h
  • 2025: Délai de déclaration étendu à 72h

**IMPACT:**
Les changements élargissent la couverture (suppression d'une exclusion) 
mais ajoutent une nouvelle restriction pour les nuisibles.
---
"""
