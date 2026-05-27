/**
 * 设置页面功能模块
 * 包含：密码显示/隐藏、标签页状态保持
 */

// 密码显示/隐藏功能
document.querySelectorAll('.toggle-password').forEach(button => {
    button.addEventListener('click', function () {
        const input = this.parentElement.querySelector('input');
        const icon = this.querySelector('i');
        if (input.type === 'password') {
            input.type = 'text';
            icon.classList.replace('bi-eye', 'bi-eye-slash');
        } else {
            input.type = 'password';
            icon.classList.replace('bi-eye-slash', 'bi-eye');
        }
    });
});

// 页面加载时恢复上次选中的标签页
document.addEventListener("DOMContentLoaded", function() {
    var activeTab = localStorage.getItem('activeSettingsTab');
    if (activeTab) {
        var tabEl = document.querySelector('button[data-bs-target="' + activeTab + '"]');
        if (tabEl) {
            var tab = new bootstrap.Tab(tabEl);
            tab.show();
        }
    }
});

// 标签页切换时保存状态到本地存储
document.querySelectorAll('button[data-bs-toggle="pill"]').forEach(tabEl => {
    tabEl.addEventListener('shown.bs.tab', function (event) {
        localStorage.setItem('activeSettingsTab', event.target.getAttribute('data-bs-target'));
    });
});