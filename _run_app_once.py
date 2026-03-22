import sys
sys.path.insert(0, r"c:\Users\Dell\Downloads\expense-main\expense-main")
from app import create_app
app = create_app()
app.run(host="0.0.0.0", port=5000, debug=False, use_reloader=False)
