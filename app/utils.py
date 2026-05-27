import cv2, os, time, threading
import numpy as np
from openvino.runtime import Core, AsyncInferQueue
from app import db 
from app.models import DetectionLog
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.image import MIMEImage
from config import Config

class YOLOv8Detector:
    def __init__(self, model_path, conf_thres=0.25, iou_thres=0.45):
        self.conf_thres = conf_thres
        self.iou_thres = iou_thres
        try:
            self.core = Core()
            model = self.core.read_model(model_path)
            self.compiled_model = self.core.compile_model(model, "CPU")
            self.input_layer = self.compiled_model.input(0)
            self.output_layer = self.compiled_model.output(0)
            self.img_size = (640, 640) 
            self.classes = ['Fire', 'Smoke'] 
            self.last_alert = None
            self.infer_queue = AsyncInferQueue(self.compiled_model, jobs = 2)
            self.infer_queue.set_callback(self.async_callback)
            self.async_detections = []
            self.latest_stats = {"count": 0, "avg_conf": 0.0, "speed": 0.0}
        except Exception as e:
            print(f"❌ OpenVINO 模型加载失败: {e}")
            self.compiled_model = None

    def preprocess(self, img):
        self.img_height, self.img_width = img.shape[:2]
        img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        img_input = cv2.resize(img_rgb, self.img_size)
        img_input = img_input / 255.0
        img_input = img_input.transpose(2, 0, 1)
        img_input = np.expand_dims(img_input, axis=0).astype(np.float32)
        return img_input

    def postprocess(self, outputs, conf_thres, iou_thres):
        
        predictions = np.squeeze(outputs).T  #  [1, 6, 8400] 
        scores = np.max(predictions[:, 4:], axis=1)
        mask = scores > conf_thres   # 过滤低置信度
        predictions = predictions[mask]
        scores = scores[mask]
    
        if len(scores) == 0:
            return []

        class_ids = np.argmax(predictions[:, 4:], axis=1)
        boxes = predictions[:, :4]
        
        # 缩放坐标回到原图大小
        input_shape = np.array([self.img_size[1], self.img_size[0], self.img_size[1], self.img_size[0]])
        boxes = boxes / input_shape
        boxes[:, 0] = (boxes[:, 0] - 0.5 * boxes[:, 2]) * self.img_width
        boxes[:, 1] = (boxes[:, 1] - 0.5 * boxes[:, 3]) * self.img_height
        boxes[:, 2] = boxes[:, 2] * self.img_width
        boxes[:, 3] = boxes[:, 3] * self.img_height
        
        indices = cv2.dnn.NMSBoxes(boxes.tolist(), scores.tolist(), conf_thres, iou_thres)
        
        detections = []
        if len(indices) > 0:
            for i in indices.flatten():
                detections.append({
                    "box": boxes[i].astype(int),
                    "conf": float(scores[i]),
                    "label": self.classes[class_ids[i]]
                })
        return detections

    def draw_detections(self, img, detections, thickness=2, font_scale=0.7):
        for d in detections:
            x, y, w, h = d['box']
            name = d['label']
            conf = d['conf']
            color = (0, 0, 255) if name.lower() == 'fire' else (255, 0, 0)
            
            cv2.rectangle(img, (x, y), (x + w, y + h), color, thickness)
            label = f"{name} {conf:.2f}"
            (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, font_scale, 2)
            cv2.rectangle(img, (x, y - th - 10), (x + tw, y), color, -1)
            cv2.putText(img, label, (x, y - 5), cv2.FONT_HERSHEY_SIMPLEX, 
                        font_scale, (255, 255, 255), 2, cv2.LINE_AA)
        return img

    def async_callback(self, infer_request, userdata):
        """
        异步推理完成后的回调函数
        userdata 包含我们传入的额外信息（比如开始时间，用于计算耗时）
        """
        start_time = userdata['start_time']
        result = infer_request.get_output_tensor(0).data
        detections = self.postprocess(result, self.conf_thres, self.iou_thres) # 执行后处理
        self.async_detections = detections # 更新实例变量
    
        # 计算推理速度并更新状态
        count = len(detections)
        avg_conf = sum([d['conf'] for d in detections]) / count if count > 0 else 0
        inference_time = (time.time() - start_time) * 1000 
        
        self.latest_stats = {
            "count": count,
            "avg_conf": round(avg_conf * 100, 2),
            "speed": round(inference_time, 2)
        }
    
    def _run_inference(self, img, conf_thres, iou_thres):
        if self.compiled_model is None: return img, []
        
        img_input = self.preprocess(img)
        result = self.compiled_model([img_input])[self.output_layer]
        
        detections = self.postprocess(result, conf_thres, iou_thres)
        return detections

    def detect_image(self, img, conf_thres=None, iou_thres=None):
        c = conf_thres if conf_thres else self.conf_thres
        i = iou_thres if iou_thres else self.iou_thres
        detections = self._run_inference(img, c, i)
        img = self.draw_detections(img, detections, thickness=2, font_scale=0.7)
        return img, detections

    def detect_video_frame(self, img, conf_thres=None, iou_thres=None):
        c = conf_thres if conf_thres else self.conf_thres
        i = iou_thres if iou_thres else self.iou_thres
        detections = self._run_inference(img, c, i)
        img = self.draw_detections(img, detections, thickness=4, font_scale=0.9)
        return img, detections

    def update_thresholds(self, conf_thres, iou_thres):
        self.conf_thres = float(conf_thres)
        self.iou_thres = float(iou_thres)


def gen_frames(video_source=0, detector=None):
    """
    生成视频帧流, 用于上传视频检测
    :param video_source: 视频源（0 表示默认摄像头）
    :param detector: 检测器实例
    :return: 视频帧流
    """
    
    cap = cv2.VideoCapture(video_source)
    frame_count = 0 
    last_detections = []

    while cap.isOpened():
        success, frame = cap.read()
        if not success: break
            
        if detector:
            start_time = time.time() 
            if frame_count % 3 == 0:  # 每3帧进行一次推理
                frame, last_detections = detector.detect_video_frame(frame)
                count = len(last_detections) # 计算并存储当前帧状态
                avg_conf = sum([d['conf'] for d in last_detections]) / count if count > 0 else 0
                inference_time = (time.time() - start_time) * 1000 # 转为毫秒
                detector.latest_stats = {
                    "count": count,
                    "avg_conf": round(avg_conf * 100, 2),
                    "speed": round(inference_time, 2)
                }
            else:
                frame = detector.draw_detections(frame, last_detections, thickness=4, font_scale=0.9)
        
        frame_count += 1
        ret, buffer = cv2.imencode('.jpg', frame)
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')
    cap.release()



def gen_frames_time(video_source=0, detector=None, app=None, user_email=None):
    """
    生成视频帧流, 用于实时监测
    :param video_source: 视频源（0 表示默认摄像头）
    :param detector: 检测器实例
    :param app: 应用实例
    :param user_email: 用户邮箱
    :return: 视频帧流
    """
    
    cap = cv2.VideoCapture(video_source)
    last_alert_time = 0   
    last_event_type = None  

    while cap.isOpened():
        success, frame = cap.read()
        if not success: break
        if detector:
            if detector.infer_queue.is_ready(): # 异步提交推理

                img_input = detector.preprocess(frame.copy())
                userdata = {'start_time': time.time()}
                detector.infer_queue.start_async({detector.input_layer.any_name: img_input}, userdata=userdata)
    
            current_detections = detector.async_detections 
            targets = [d for d in current_detections if d['label'].lower() in ['fire', 'smoke']]

            if targets: # 优先处理'fire'事件
                has_fire = any(d['label'].lower() == 'fire' for d in targets)
                event_type = 'Fire' if has_fire else 'Smoke'
                relevant_targets = [d for d in targets if d['label'].lower() == event_type.lower()]
                highest_conf = max(d['conf'] for d in relevant_targets)
                
                detector.last_alert = True
                detector.last_type = event_type
                detector.last_conf = highest_conf

                cooldown = 3.0  # 发送邮箱信息的冷却时间为3秒
                is_urgent_fire = (event_type == 'Fire' and last_event_type != 'Fire')
                
                if app and ((time.time() - last_alert_time > cooldown) or is_urgent_fire):
                    last_alert_time = time.time()
                    last_event_type = event_type
                    
                    filename = f"alert_{int(time.time())}.jpg"
                    save_dir = os.path.join('app', 'static', 'alerts')
                    os.makedirs(save_dir, exist_ok=True)
                    filepath = os.path.join(save_dir, filename)
                    cv2.imwrite(filepath, frame)
                    
                    with app.app_context():
                        log = DetectionLog(
                            event_type=event_type,  
                            confidence=highest_conf,
                            image_path=f"alerts/{filename}"
                        )
                        db.session.add(log)
                        db.session.commit()

                    if event_type == 'Fire' and user_email:
                        with app.app_context():
                            from app.models import User
                            user = User.query.filter_by(alert_email=user_email).first()
                            s_email = user.sender_email if user else None
                            s_code = user.sender_auth_code if user else None

                        trigger_email_alert(user_email, event_type, highest_conf, filepath, s_email, s_code)
            else:
                detector.last_alert = False
                detector.last_type = None
                detector.last_conf = 0.0

            frame = detector.draw_detections(frame, current_detections, thickness=4, font_scale=0.9)
        
        ret, buffer = cv2.imencode('.jpg', frame)
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')
    cap.release()


def send_email_async(to_email, event_type, confidence, image_path, sender_email=None, sender_auth_code=None):
    """后台发送邮件的实际执行函数"""
    try:
        actual_sender = sender_email if sender_email else Config.SENDER_EMAIL
        actual_password = sender_auth_code if sender_auth_code else Config.SENDER_PASSWORD

        msg = MIMEMultipart()
        msg['From'] = actual_sender
        msg['To'] = to_email
        msg['Subject'] = f"⚠️ FireGuard 警报：检测到 {event_type} !"

        body = f"监控系统于 {time.strftime('%Y-%m-%d %H:%M:%S')} 检测到 {event_type}。\n置信度：{confidence:.2f}\n请立即前往现场确认！"
        msg.attach(MIMEText(body, 'plain'))

        # 读取并附加图片
        if os.path.exists(image_path):
            with open(image_path, 'rb') as f:
                img_data = f.read()
            image = MIMEImage(img_data, name=os.path.basename(image_path))
            msg.attach(image)
        
        server = smtplib.SMTP_SSL(Config.SMTP_SERVER, Config.SMTP_PORT)
        server.login(actual_sender, actual_password)
        server.send_message(msg)
        server.quit()
        
        print(f"✅ 报警邮件已成功发送至: {to_email} (发件账户: {actual_sender})")
        
    except Exception as e:
        print(f"❌ 邮件发送失败: {e}")


"""触发多线程发邮件，防止视频流卡顿"""
def trigger_email_alert(to_email, event_type, confidence, image_path, s_email=None, s_code=None):
    
    if to_email:
        thread = threading.Thread(
            target=send_email_async, 
            args=(to_email, event_type, confidence, image_path, s_email, s_code))
        thread.start()