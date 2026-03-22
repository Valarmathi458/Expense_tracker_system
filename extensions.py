"""
extensions.py
=============
All Flask extensions are instantiated here WITHOUT an app object.
app.py calls .init_app(app) on each one inside create_app().
This pattern completely eliminates circular import errors.
"""

from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_bcrypt import Bcrypt
from flask_jwt_extended import JWTManager
from flask_mail import Mail

db = SQLAlchemy()
login_manager = LoginManager()
bcrypt = Bcrypt()
jwt = JWTManager()
mail = Mail()
