from app import db, login_manager
from flask_login import UserMixin
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash

# 登录管理器加载用户
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# 用户模型
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(128))
    alert_email = db.Column(db.String(120), unique=True, nullable=True)
    sender_email = db.Column(db.String(120), nullable=True)
    sender_auth_code = db.Column(db.String(120), nullable=True)
    ip_camera_url = db.Column(db.String(200), nullable=True)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

# 检测日志模型
class DetectionLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    timestamp = db.Column(db.DateTime, default=datetime.now)
    event_type = db.Column(db.String(50)) 
    confidence = db.Column(db.Float)
    image_path = db.Column(db.String(200))