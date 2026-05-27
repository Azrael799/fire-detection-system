from app import create_app, db
from app.models import User
from werkzeug.security import generate_password_hash

app = create_app() # 创建应用实例

# 初始化管理员账号
def init_admin():
    with app.app_context():
        db.create_all() 
        admin_user = User.query.filter_by(username='admin').first()
        
        if not admin_user:
            print("正在创建默认管理员账号...")
            new_admin = User(
                username='admin',
                password_hash=generate_password_hash('admin123'),
                alert_email='admin@localhost' 
            )
            db.session.add(new_admin)
            db.session.commit()
            print("管理员账号初始化成功: admin / admin123")
        else:
            print("系统就绪: 管理员账号已存在")

if __name__ == '__main__':
    init_admin()
    app.run(debug=True)