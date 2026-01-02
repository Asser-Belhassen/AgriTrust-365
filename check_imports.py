
try:
    print("Checking Flask...")
    import flask
    print("Checking Pandas...")
    import pandas
    print("Checking SQLAlchemy...")
    import flask_sqlalchemy
    print("Checking Dotenv...")
    import dotenv
    print("Checking Langchain...")
    import langchain
    print("Checking database...")
    import sys
    from pathlib import Path
    sys.path.append(str(Path.cwd()))
    sys.path.append(str(Path.cwd() / "web"))
    import database
    print("All critical imports OK!")
except Exception as e:
    print(f"FAILED: {e}")
