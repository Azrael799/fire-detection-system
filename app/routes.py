import os, cv2, time, glob
import pandas as pd
from flask import Blueprint, render_template, Response, request, redirect, url_for, flash, jsonify, session, current_app, send_file
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash
from app import db
from app.models import User, DetectionLog
from app.utils import YOLOv8Detector, gen_frames, gen_frames_time
from config import Config
from io import BytesIO

main = Blueprint('main', __name__)

# 初始化检测模型
def get_default_model():
    models_dir = Config.MODELS_PATH
    if os.path.exists(models_dir):
        xml_files = sorted([f for f in os.listdir(models_dir) if f.endswith('.xml')])
        if xml_files:
            return os.path.join(models_dir, xml_files[0])
    return None

# 生成唯一文件名
def get_unique_filename(directory, filename):
    """如果文件存在，自动加上 (1), (2) 等后缀"""
    name, ext = os.path.splitext(filename)
    counter = 1
    new_filename = filename
    while os.path.exists(os.path.join(directory, new_filename)):
        new_filename = f"{name}({counter}){ext}"
        counter += 1
    return new_filename

# 初始化检测器
try:
    target_model = get_default_model()
    detector = YOLOv8Detector(target_model if target_model else Config.MODEL_PATH)
except Exception as e:
    detector = None
    print(f"检测模型加载失败: {e}")

# 首页路由：引导至登录或仪表盘
@main.route('/')
def index():
    if not current_user.is_authenticated:
        return redirect(url_for('main.login'))
    return redirect(url_for('main.dashboard'))

# 登录与认证 
@main.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))
        
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            login_user(user)
            return redirect(url_for('main.dashboard'))
        else:
            flash('用户名或密码错误', 'danger')
            
    return render_template('login.html')

# 登出 
@main.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('main.login'))

# 仪表盘：显示实时监控
@main.route('/dashboard')
@login_required
def dashboard():
    return render_template('dashboard.html')

# 系统测试--视频
@main.route('/video_feed')
@login_required
def video_feed():
    video_path = session.get('current_test_video')
    if not video_path or not os.path.exists(video_path):
        return "No test video found", 404
    return Response(gen_frames(video_path, detector), 
                    mimetype='multipart/x-mixed-replace; boundary=frame')

# 视频统计接口
@main.route('/video_stats')
@login_required
def video_stats():
    stats = getattr(detector, 'latest_stats', {"count": 0, "avg_conf": 0, "speed": 0})
    return jsonify(stats)

# 报警状态检查接口
@main.route('/check_alert')
@login_required
def check_alert():
    if detector and detector.last_alert:
        return jsonify({
            "alert": True,
            "type": detector.last_type, 
            "conf": detector.last_conf
        })
    return jsonify({"alert": False})

# 日志记录
@main.route('/history')
@login_required
def history():
    page = request.args.get('page', 1, type=int)
    pagination = DetectionLog.query.order_by(DetectionLog.timestamp.desc()).paginate(page=page, per_page=10, error_out=False)
    logs = pagination.items
    return render_template('history.html', logs=logs, pagination=pagination)

# 日志处理 -- 删除
@main.route('/delete_log/<int:log_id>')
@login_required
def delete_log(log_id):
    log = DetectionLog.query.get_or_404(log_id)
    db.session.delete(log)
    db.session.commit()
    flash('报警记录已成功删除', 'success')
    return redirect(url_for('main.history'))

# 日志处理 -- 多选
@main.route('/bulk_action', methods=['POST'])
@login_required
def bulk_action():
    action = request.form.get('action')
    log_ids = request.form.getlist('log_ids') 
    
    if not log_ids:
        flash('请先在表格中勾选需要操作的记录', 'warning')
        return redirect(url_for('main.history'))
        
    # 查询出所有被选中的日志对象
    logs = DetectionLog.query.filter(DetectionLog.id.in_(log_ids)).all()
    
    if action == 'delete':
        for log in logs:
            # （可选）在这里也可以加入删除对应本地静态图片文件的逻辑
            db.session.delete(log)
        db.session.commit()
        flash(f'成功删除 {len(logs)} 条记录', 'success')
        return redirect(url_for('main.history'))
        
    elif action == 'export':
            import os
            from openpyxl.drawing.image import Image as OpenpyxlImage
            from openpyxl.styles import Alignment
            
            data = []
            for log in logs:
                data.append({
                    '记录ID': log.id,
                    '报警时间': log.timestamp.strftime('%Y-%m-%d %H:%M:%S'),
                    '目标类型': log.event_type,
                    '置信度': round(log.confidence, 2),
                    '截图预览': ""  # 给图片留出空列
                })
                
            df = pd.DataFrame(data)
            output = BytesIO()
            
            with pd.ExcelWriter(output, engine='openpyxl') as writer:
                df.to_excel(writer, index=False, sheet_name='检测日志')
                worksheet = writer.sheets['检测日志']

                center_alignment = Alignment(horizontal='center', vertical='center')
                worksheet.column_dimensions['B'].width = 30 # 时间列
                worksheet.column_dimensions['E'].width = 40  # 图片列
                
                for row in worksheet.iter_rows():
                    for cell in row:
                        cell.alignment = center_alignment

                for i, log in enumerate(logs):
                    row_idx = i + 2
                    worksheet.row_dimensions[row_idx].height = 60 

                    img_path = os.path.join(current_app.root_path, 'static', log.image_path)
                    
                    if os.path.exists(img_path):
                        try:
                            img = OpenpyxlImage(img_path)
                            img.width = 100
                            img.height = 75
                            worksheet.add_image(img, f'E{row_idx}')
                        except Exception as e:
                            print(f"图片 {log.id} 插入失败: {e}")

            output.seek(0)
            filename = f"Alert_Logs_With_Images_{time.strftime('%Y%m%d_%H%M%S')}.xlsx"
            return send_file(
                output,
                as_attachment=True,
                download_name=filename,
                mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            )

# 实时监测 -- 动态调节阈值
@main.route('/update_live_thresholds', methods=['POST'])
@login_required
def update_live_thresholds():
    data = request.json
    if detector:
        detector.update_thresholds(data.get('conf', 0.25), data.get('iou', 0.45))
    return jsonify({"status": "success"})

# 实时监测
@main.route('/live_feed/<int:camera_id>')
@login_required
def live_feed(camera_id):
    app = current_app._get_current_object() # 传递真实 app 对象给生成器，以便在生成器内部使用数据库上下文
    user_email = current_user.alert_email
    if camera_id == 2:
        source = current_user.ip_camera_url
    else:
        source = camera_id 
    return Response(gen_frames_time(source, detector, app, user_email), 
                    mimetype='multipart/x-mixed-replace; boundary=frame')

# 系统测试
@main.route('/test', methods=['GET', 'POST'])
@login_required
def test():
    result = None
    conf_val = float(request.form.get('conf', 0.25)) if request.method == 'POST' else 0.25
    iou_val = float(request.form.get('iou', 0.45)) if request.method == 'POST' else 0.45
    
    if request.method == 'POST':
        file = request.files.get('file')
        file_type = request.form.get('type')
        
        if file and file.filename != '':
            filename = secure_filename(file.filename)
            session['last_test_file'] = filename 
            raw_filepath = os.path.join(Config.UPLOAD_FOLDER, filename)
            file.save(raw_filepath)
        else:
            filename = session.get('last_test_file')
            if not filename:
                return "请先上传文件", 400
            raw_filepath = os.path.join(Config.UPLOAD_FOLDER, filename)

        if detector:
            detector.update_thresholds(conf_val, iou_val)
            if file_type == 'image':
                orig_img = cv2.imread(raw_filepath)
                h, w, _ = orig_img.shape
                
                raw_filename = f"raw_{int(time.time()*1000)}_{filename}"
                raw_save_path = os.path.join('app/static/results', raw_filename)
                cv2.imwrite(raw_save_path, orig_img)
                
                start_time = time.time()
                img, detections = detector.detect_image(orig_img.copy(), conf_thres=conf_val, iou_thres=iou_val)
                end_time = time.time()
                
                fps = 1.0 / (end_time - start_time) if (end_time - start_time) > 0 else 0
                
                # 存入画满所有框的最终图
                result_filename = f"res_{int(time.time()*1000)}_{filename}"
                save_path = os.path.join('app/static/results', result_filename)
                cv2.imwrite(save_path, img)
                
                avg_conf = sum([d.get('conf', 0) for d in detections]) / len(detections) if detections else 0
                
                target_details = []
                for d in detections:
                    # 将坐标转换为百分比，方便前端使用 CSS 动态画框（适应不同屏幕分辨率）
                    box_css = ""
                    box = d.get('box')
                    if box is not None and len(box) >= 4:
                        x, y, bw, bh = box
                        left_pct = (x / w) * 100
                        top_pct = (y / h) * 100
                        width_pct = (bw / w) * 100
                        height_pct = (bh / h) * 100
                        box_css = f"left: {left_pct}%; top: {top_pct}%; width: {width_pct}%; height: {height_pct}%;"

                    target_details.append({
                        "conf": round(d.get('conf', 0) * 100, 2),
                        "label": d.get('label', 'unknown'),
                        "box_css": box_css  # 传入前端的样式数据
                    })

                result = {
                    "avg_conf": avg_conf,
                    "count": len(detections),
                    "type": 'image',
                    "file_path": result_filename,
                    "raw_file_path": raw_filename, 
                    "details": target_details,
                    "fps": round(fps, 2)
                }

            elif file_type == 'video':
                # 将上传的视频路径存入 session
                session['current_test_video'] = raw_filepath
                
                # 快速获取视频基本信息用于数据反馈
                cap = cv2.VideoCapture(raw_filepath)
                fps = round(cap.get(cv2.CAP_PROP_FPS) or 25.0, 2)
                cap.release()

                # 返回结果，告诉前端可以开始加载流了
                result = {
                    "type": 'video',
                    "file_path": 'streaming', # 标记位，告诉前端切换到流模式
                    "fps": fps,
                    "avg_conf": 0, # 流模式下动态变化，初始给0
                    "count": 0
                }
    
    return render_template('test.html', result=result, conf_val=conf_val, iou_val=iou_val)

# 系统设置
@main.route('/settings', methods=['GET', 'POST'])
@login_required
def settings():
    models_dir = Config.MODELS_PATH
    if not os.path.exists(models_dir):
        os.makedirs(models_dir)
    available_models = sorted([f for f in os.listdir(models_dir) if f.endswith('.xml')])

    if 'CURRENT_MODEL' in current_app.config:
        current_model_name = current_app.config['CURRENT_MODEL']
    elif available_models:
        current_model_name = available_models[0] 
    else:
        current_model_name = os.path.basename(Config.MODEL_PATH)

    if request.method == 'POST':
        if 'ip_camera_url' in request.form:

            new_username = request.form.get('username')
            new_ip_webcam = request.form.get('ip_camera_url')
            new_email = request.form.get('alert_email')
            new_password = request.form.get('new_password') 
            
            if new_username and new_username != current_user.username:
                existing_user = User.query.filter_by(username=new_username).first()
                if existing_user:
                    flash('用户名已存在', 'danger')
                    return redirect(url_for('main.settings'))
                current_user.username = new_username
            
            current_user.alert_email = new_email
            current_user.ip_camera_url = new_ip_webcam
            
            if new_password and len(new_password.strip()) > 6:
                current_user.password_hash = generate_password_hash(new_password)
                
        elif 'sender_email' in request.form:
            new_sender_email = request.form.get('sender_email')
            new_sender_auth_code = request.form.get('sender_auth_code')
            current_user.sender_email = new_sender_email
            current_user.sender_auth_code = new_sender_auth_code
        
        db.session.commit()
        flash('个人配置已更新！', 'success')
        return redirect(url_for('main.settings'))
        
    return render_template('settings.html', 
                           available_models=available_models, 
                           current_model_name=current_model_name)

# 模型上传
@main.route('/upload_model', methods=['POST'])
@login_required
def upload_model():
    if 'model_files' not in request.files:
        flash('未检测到文件上传', 'danger')
        return redirect(url_for('main.settings'))
        
    files = request.files.getlist('model_files')
    if not files or files[0].filename == '':
        flash('请选择要上传的模型文件 (.xml 和 .bin)', 'warning')
        return redirect(url_for('main.settings'))

    allowed_extensions = {'.xml', '.bin'}
    uploaded_extensions = {os.path.splitext(f.filename)[1].lower() for f in files}
    
    if not allowed_extensions.issubset(uploaded_extensions):
        flash('上传失败：必须同时包含 .xml 和 .bin 文件！', 'danger')
        return redirect(url_for('main.settings'))

    models_dir = Config.MODELS_PATH
    if not os.path.exists(models_dir):
        os.makedirs(models_dir)

    for file in files:
        ext = os.path.splitext(file.filename)[1].lower()
        if ext in allowed_extensions:
            # 使用 secure_filename 保证安全
            safe_filename = secure_filename(file.filename)
            save_path = os.path.join(models_dir, safe_filename)
            file.save(save_path)
            
    flash('模型组件上传成功！', 'success')
    return redirect(url_for('main.settings'))

# 模型热切换(装载)
@main.route('/load_model', methods=['POST'])
@login_required
def load_model():
    global detector # 必须声明全局变量，以便替换整个系统的检测器实例
    
    selected_model = request.form.get('selected_model')
    if selected_model:
        model_path = os.path.join(Config.MODELS_PATH, selected_model)
        
        if os.path.exists(model_path):
            try:
                detector = YOLOv8Detector(model_path)
 
                current_app.config['CURRENT_MODEL'] = selected_model
                flash(f'模型 [{selected_model}] 已成功装载，系统模型已切换！', 'success')
            except Exception as e:
                flash(f'模型装载失败: {e}', 'danger')
        else:
            flash('找不到指定的模型文件。', 'danger')
            
    return redirect(url_for('main.settings'))