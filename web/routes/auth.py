from flask import Blueprint, request, render_template, redirect, url_for, session, flash, current_app

auth_bp = Blueprint('auth', __name__)

# Mock Users for Demo
USERS = {
    'admin': {'password': 'admin', 'role': 'insurance_employee', 'name': 'Sarah Analyst'},
    'farmer': {'password': 'farmer', 'role': 'agriculture_client', 'name': 'John Farmer', 'id_agriculteur': 'AGR_001'}
}

@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        
        user = USERS.get(username)
        if user and user['password'] == password:
            session['user'] = username
            session['role'] = user['role']
            session['name'] = user['name']
            
            # If farmer, try to assign a valid ID from the loaded data
            from app_state import get_db
            df_claims = get_db()
            
            if user['role'] == 'agriculture_client':
                 if len(df_claims) > 0:
                     valid_id = df_claims.iloc[0]['id_agriculteur']
                     session['farmer_id'] = valid_id
                 else:
                     session['farmer_id'] = 'UNKNOWN'

            return redirect(url_for('claims.index'))
        else:
            flash('Identifiants invalides', 'error')
            
    return render_template("login.html")

@auth_bp.route("/logout")
def logout():
    session.clear()
    return redirect(url_for('auth.login'))
