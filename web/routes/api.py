from flask import Blueprint, request, jsonify, flash, redirect, url_for, session, render_template
import os
import tempfile
import time
from app_state import satellite, rl, actuarial_pricing_engine
from database import get_all_claims

api_bp = Blueprint('api', __name__)

# AI State (centralized here for now or in app_state)
vectorstore = None
qa_chain = None
orchestrator = None

def init_ai_vectorstore():
    global vectorstore, qa_chain, orchestrator
    
    # Initialize orchestrator if not already done
    if orchestrator is None:
        from ai.orchestrator import ChatOrchestrator
        orchestrator = ChatOrchestrator()
        print("✅ AI Assistant: Orchestrator initialized.")
    
    # Initialize vectorstore for contract agent if not already done
    if vectorstore is None:
        try:
            from ai.rag.loader import load_contract
            from ai.rag.vectorstore import build_vectorstore
            from ai.agents.contract_agent import contract_agent
            
            contract_path = "data/contracts/CONTRAT TEST.pdf"
            if os.path.exists(contract_path):
                docs = load_contract(contract_path)
                vectorstore = build_vectorstore(docs)
                qa_chain = contract_agent(vectorstore)
                orchestrator.set_vectorstore(vectorstore, qa_chain)
                print("✅ AI Assistant: Vectorstore initialized and linked to orchestrator.")
        except Exception as e:
            print(f"[AI Assistant Error] {e}")

@api_bp.route("/api/chat", methods=["POST"])
def chat():
    global orchestrator
    
    # Initialize AI system
    init_ai_vectorstore()
    
    data = request.json
    question = data.get("question", "")
    
    if not question or not question.strip():
        return jsonify({"answer": "Je n'ai pas reçu de question. Que puis-je faire pour vous ?"})
    
    try:
        # Context extraction: check if user has a claim
        from app_state import rl
        claim_data = None
        
        if 'user' in session and session.get('role') == 'agriculture_client':
            farmer_id = session.get('farmer_id')
            from database import get_farmer_claims
            claims_df = get_farmer_claims(farmer_id)
            if not claims_df.empty:
                # Take the most recent claim as context
                claim_data = claims_df.iloc[-1].to_dict()
        
        # Use orchestrator to process the message with RL engine and claim context
        answer = orchestrator.process_message(question, claim_data=claim_data, rl_engine=rl)
        
        # Log event for monitoring
        try:
            from core.monitoring import monitor
            monitor.log_event(monitor.MetricEvent(
                event_type="chat_interaction",
                details={
                    "question_len": len(question),
                    "has_claim_context": claim_data is not None,
                    "answer_len": len(answer)
                }
            ))
        except Exception as e:
            print(f"[Monitoring Log Error] {e}")

        return jsonify({"answer": answer})
    
    except Exception as e:
        error_msg = str(e)
        print(f"[Chat Error] {error_msg}")
        
        if "401" in error_msg:
            return jsonify({"answer": "Erreur AI (401): Clé API invalide. Si vous utilisez un fournisseur autre qu'OpenAI, assurez-vous de configurer OPENAI_API_BASE dans le fichier .env."})
        
        return jsonify({"answer": f"Désolé, une erreur est survenue : {error_msg}"})

@api_bp.route("/api/ai/upload", methods=["POST"])
def upload():
    global vectorstore, qa_chain, orchestrator
    if 'file' not in request.files: return jsonify({"success": False, "error": "No file"}), 400
    file = request.files['file']
    if file.filename == '': return jsonify({"success": False, "error": "No selected file"}), 400
    
    if file:
        from ai.rag.loader import load_contract
        from ai.rag.vectorstore import build_vectorstore
        from ai.agents.contract_agent import contract_agent
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
            file.save(tmp.name)
            tmp_path = tmp.name
        
        try:
            docs = load_contract(tmp_path)
            vectorstore = build_vectorstore(docs)
            qa_chain = contract_agent(vectorstore)
            
            # Update orchestrator with new contract
            if orchestrator:
                orchestrator.set_vectorstore(vectorstore, qa_chain)
                print(f"✅ Contract '{file.filename}' linked to orchestrator.")
            
            os.unlink(tmp_path)
            return jsonify({"success": True, "message": f"Contrat '{file.filename}' analysé."})
        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 500

@api_bp.route("/api/simulate-profile", methods=["POST"])
def simulate():
    from core.clustering import predict_cluster_from_form
    data = request.json
    try:
        if 'surface_ha' in data: data['surface_ha'] = float(data['surface_ha'])
        result = predict_cluster_from_form(data)
        return jsonify({"success": True, "result": result})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 400

# Solutions routes (could be separate or here)
@api_bp.route("/solutions")
def solutions():
    base_prices = {}
    for cluster_id in range(4):
        is_grande = cluster_id >= 2
        pricing = actuarial_pricing_engine({"culture": "olives", "surface_ha": 25 if is_grande else 5, "ndvi_mean": 0.5}, cluster_id)
        base_prices[f"p{cluster_id}"] = pricing["total"]
    return render_template("solutions.html", prices=base_prices)

@api_bp.route("/subscribe", methods=["GET", "POST"])
def subscribe():
    if 'user' not in session or session.get('role') != 'agriculture_client':
        return redirect(url_for('auth.login'))
    prediction = None
    if request.method == "POST":
        from core.clustering import predict_cluster_from_form
        try:
            prediction = predict_cluster_from_form({
                "gouvernorat": request.form.get("gouvernorat"),
                "surface_ha": float(request.form.get("surface_ha", 0)),
                "culture": request.form.get("culture"),
                "type_irrigation": request.form.get("type_irrigation")
            })
        except Exception as e:
            flash(f"Simulation error: {e}", "error")
    return render_template("subscribe.html", prediction=prediction)
