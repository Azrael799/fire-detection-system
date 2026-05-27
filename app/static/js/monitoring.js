/**
 * 实时监测模块
 * @param {Object} config - 包含相关的 API 路由
 */
function initMonitoring(config) {
    let monitoring = false;
    const toggleBtn = document.getElementById('toggleBtn');
    const videoFeed = document.getElementById('videoFeed');
    const videoContainer = document.getElementById('videoContainer');
    const statusDiv = document.getElementById('status');

    toggleBtn.addEventListener('click', () => {
        const camId = document.getElementById('cameraSelect').value;
        monitoring = !monitoring;
        if (monitoring) {
            videoFeed.src = config.getVideoUrl(camId) + "?t=" + new Date().getTime();
            videoContainer.style.display = 'block';
            toggleBtn.textContent = '⏹ 停止监测';
            statusDiv.textContent = '正在持续监测画面中的烟雾与火焰...';
            startAlertPolling();
        } else {
            videoFeed.src = '';
            videoContainer.style.display = 'none';
            toggleBtn.textContent = '▶ 开始监测';
            statusDiv.textContent = '系统待命中（未启动监测）';
        }
    });

    function startAlertPolling() {
        if (!monitoring) return;

        fetch(config.checkAlertUrl)
            .then(res => res.json())
            .then(data => {
                const alertBanner = document.getElementById('alertBanner');
                if (data.alert) {
                    // 清除之前的颜色样式
                    alertBanner.classList.remove('d-none', 'alert-danger', 'alert-warning');
                    
                    // 根据类型渲染不同的文案和颜色
                    if (data.type === 'Fire') {
                        alertBanner.classList.add('alert-danger');
                        alertBanner.innerHTML = `<strong>🚨 危险！检测到火情！</strong> 已自动记录... (置信度: ${(data.conf * 100).toFixed(1)}%)`;
                    } else if (data.type === 'Smoke') {
                        alertBanner.classList.add('alert-warning');
                        alertBanner.innerHTML = `<strong>⚠️ 警告！疑似出现烟雾！！</strong> (置信度: ${(data.conf * 100).toFixed(1)}%)`;
                    }
                } else {
                    // 画面正常时隐藏横幅
                    alertBanner.classList.add('d-none');
                }
            })
            .catch(console.error)
            .finally(() => {
                if (monitoring) {
                    // 缩短轮询间隔为1秒，保证前端极速响应
                    setTimeout(startAlertPolling, 1000);
                } else {
                    document.getElementById('alertBanner').classList.add('d-none');
                }
            });
    }
}