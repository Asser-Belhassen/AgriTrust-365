from langchain_core.runnables import RunnablePassthrough, RunnableLambda
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import PromptTemplate
from app.core.llm import llm

def contract_agent(vectorstore):
    """Create a RAG chain for answering questions about insurance contracts"""
    
    # Create a prompt template
    template = """Based on the contract text below, answer this question:

Question: {question}

Contract text:
{context}

Answer concisely using only the provided text."""
    
    prompt = PromptTemplate.from_template(template)
    
    # Create the RAG chain
    def retrieve_docs(input_dict):
        """Retrieve relevant documents from vectorstore"""
        question = input_dict["question"]
        docs = vectorstore.similarity_search(question, k=2)
        context_parts = []
        for doc in docs:
            # include more of each matched chunk so the mock extractor can find keywords like "franchise"
            text = doc.page_content[:1200]
            context_parts.append(text)
        return "\n".join(context_parts)
    
    # Build the chain
    chain = (
        {
            "context": lambda x: retrieve_docs({"question": x["question"]}),
            "question": lambda x: x["question"]
        }
        | prompt
        | llm
        | StrOutputParser()
    )
    
    return chain
