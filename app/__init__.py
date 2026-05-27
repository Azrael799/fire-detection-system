from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager

#  声明扩展对象（不绑定具体的 app）
db = SQLAlchemy()
login_manager = LoginManager()

# 创建应用实例
def create_app():
    # 创建并配置 app
    app = Flask(__name__)
    app.secret_key = 'f4e8d9c7b6a5e2f1c0d3b8a7e6f5c4d3b2a1e0f9c8b7a6d5e4f3c2b1a0'
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///fire_detection.db'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

    # 初始化扩展
    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = 'main.login'

    # 注册蓝图
    from app.routes import main as main_blueprint
    app.register_blueprint(main_blueprint)

    return app