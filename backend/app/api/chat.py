from fastapi import APIRouter, UploadFile, File
from pydantic import BaseModel
import tempfile
import os
from pathlib import Path

from ..rag.loader import load_contract
from ..rag.vertorstore import build_vectorstore
from ..agents.contract_agent import contract_agent
from ..agents.claim_agent import claim_agent
from ..agents.fraud_agent import fraud_agent

router = APIRouter()

# ⚠️ chemin ABSOLU depuis backend/
# Initialize vectorstore only when needed to avoid quota errors during startup
vectorstore = None
qa_chain = None

def init_vectorstore():
    global vectorstore, qa_chain
    if vectorstore is None:
        try:
            docs = load_contract("data/contracts/CONTRAT TEST.pdf")
            vectorstore = build_vectorstore(docs)
            qa_chain = contract_agent(vectorstore)
        except Exception as e:
            print(f"⚠️ Warning: Could not initialize vectorstore: {e}")

class ChatRequest(BaseModel):
    question: str

@router.post("/")
def chat(req: ChatRequest):
    init_vectorstore()
    if qa_chain is None:
        return {"answer": "The vectorstore could not be initialized. Please check your OpenAI API key and quota."}
    try:
        result = qa_chain.invoke({"question": req.question})
        return {"answer": result}
    except Exception as e:
        return {"answer": f"Error: {str(e)}"}


@router.post("/init")
def init_endpoint():
    """Explicitly initialize or reinitialize the vectorstore"""
    init_vectorstore()
    if vectorstore is None:
        return {"status": "error", "message": "Vectorstore initialization failed."}
    return {"status": "ok", "message": "Vectorstore initialized successfully."}


@router.post("/upload")
def upload_contract(file: UploadFile = File(...)):
    """Upload and load a PDF contract"""
    global vectorstore, qa_chain
    try:
        # Save uploaded file to temporary location
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
            content = file.file.read()
            tmp.write(content)
            tmp_path = tmp.name
        
        # Load and process the contract
        docs = load_contract(tmp_path)
        vectorstore = build_vectorstore(docs)
        qa_chain = contract_agent(vectorstore)
        
        # Clean up temp file
        os.unlink(tmp_path)
        
        return {"status": "ok", "message": f"Contract '{file.filename}' loaded successfully."}
    except Exception as e:
        return {"status": "error", "message": f"Failed to load contract: {str(e)}"}


class ClaimRequest(BaseModel):
    date: str
    type: str
    description: str


@router.post("/claim")
def claim_endpoint(req: ClaimRequest):
    """Test the claim agent: returns validation for a claim payload"""
    res = claim_agent(req.__dict__)
    return res


class FraudRequest(BaseModel):
    amount: float
    previous_claims: int


@router.post("/fraud")
def fraud_endpoint(req: FraudRequest):
    """Test the fraud agent: returns fraud score and flag"""
    res = fraud_agent(req.amount, req.previous_claims)
    return res
