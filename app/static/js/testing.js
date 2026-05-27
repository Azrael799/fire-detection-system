/**
 * 系统测试模块
 */
const TestModule = {
    // 1. 滑块防抖处理
    initAutoSubmit: function(apiUrl) {
        let debounceTimer;
        document.addEventListener('input', (e) => {
            if (e.target.id === 'confInput' || e.target.id === 'iouInput') {
                clearTimeout(debounceTimer);
                debounceTimer = setTimeout(() => {
                    const testForm = document.getElementById('testForm');
                    const formData = new FormData(testForm);
                    const submitBtn = document.getElementById('submitBtn');
                    
                    submitBtn.innerText = '处理中...';

                    fetch(apiUrl, { method: "POST", body: formData })
                        .then(res => res.text())
                        .then(html => {
                            const parser = new DOMParser();
                            const doc = parser.parseFromString(html, 'text/html');
                            document.getElementById('preview-body').innerHTML = doc.getElementById('preview-body').innerHTML;
                            document.getElementById('feedback-body').innerHTML = doc.getElementById('feedback-body').innerHTML;
                            submitBtn.innerText = '开始检测';
                        });
                }, 500);
            }
        });
    },

    // 2. 独立目标筛选逻辑
    initTargetSelector: function() {
        document.addEventListener('change', (e) => {
            if (e.target && e.target.id === 'targetSelect') {
                const select = e.target;
                const boxOverlay = document.getElementById('box-overlay');
                const boxLabel = document.getElementById('box-label');
                const imgPreview = document.getElementById('preview-img');
                const typeEl = document.getElementById('dt-type');
                const confEl = document.getElementById('dt-conf');

                if (select.value === "") {
                    boxOverlay.style.display = 'none';
                    imgPreview.src = imgPreview.dataset.resPath;
                    if(typeEl) typeEl.innerText = 'None';
                    if(confEl) confEl.innerText = 'None';
                } else {
                    const details = JSON.parse(select.dataset.details || "[]");
                    const target = details[parseInt(select.value)];
                    if (target) {
                        imgPreview.src = imgPreview.dataset.rawPath;
                        const isSmoke = target.label.toLowerCase().includes('smoke');
                        const color = isSmoke ? '#3b82f6' : '#ef4444';
                        
                        boxOverlay.style.cssText = `border: 3px solid ${color}; position: absolute; pointer-events: none; display: block; ${target.box_css}`;
                        boxLabel.innerText = `${target.label} ${target.conf}%`;
                        boxLabel.style.backgroundColor = color;
                        
                        if(typeEl) typeEl.innerText = target.label;
                        if(confEl) confEl.innerText = target.conf + '%';
                    }
                }
            }
        });
    },

    // 3. 视频统计数据轮询
    initStatsPolling: function(statsUrl) {
        setInterval(() => {
            fetch(statsUrl)
                .then(res => res.json())
                .then(data => {
                    if (document.getElementById('stat-conf')) {
                        document.getElementById('stat-conf').innerText = data.avg_conf + '%';
                        document.getElementById('stat-speed').innerText = data.speed + ' ms';
                        document.getElementById('stat-count').innerText = data.count + ' 个';
                    }
                })
                .catch(err => console.error("Stats error:", err));
        }, 500);
    }
};