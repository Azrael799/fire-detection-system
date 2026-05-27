/**
 * 报警历史记录页面的交互逻辑
 * 处理全选/取消全选功能
 */
document.addEventListener('DOMContentLoaded', function() {
    const selectAllCheckbox = document.getElementById('selectAll');
    const logCheckboxes = document.querySelectorAll('.log-checkbox');

    if (selectAllCheckbox) {
        // 全选/取消全选逻辑
        selectAllCheckbox.addEventListener('change', function(e) {
            logCheckboxes.forEach(cb => cb.checked = e.target.checked);
        });

        // 监听单个复选框状态变化，同步更新全选框
        logCheckboxes.forEach(cb => {
            cb.addEventListener('change', function() {
                if (!this.checked) {
                    selectAllCheckbox.checked = false;
                } else {
                    const allChecked = Array.from(logCheckboxes).every(c => c.checked);
                    selectAllCheckbox.checked = allChecked;
                }
            });
        });
    }
});