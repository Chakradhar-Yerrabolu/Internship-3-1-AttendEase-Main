document.addEventListener('DOMContentLoaded', () => {
    const themeSelect = document.getElementById('themeSelect');
    const savedTheme = localStorage.getItem('attendease-theme') || 'system';

    function applyTheme(theme) {
        document.body.dataset.theme = theme;
        if (themeSelect) {
            themeSelect.value = theme;
        }
        localStorage.setItem('attendease-theme', theme);
    }

    applyTheme(savedTheme);

    if (themeSelect) {
        themeSelect.addEventListener('change', () => applyTheme(themeSelect.value));
    }

    document.querySelectorAll('.flash').forEach((flash) => {
        window.setTimeout(() => {
            if (flash.parentNode) {
                flash.remove();
            }
        }, 6000);
    });
});

function togglePassword(inputId, button) {
    const input = document.getElementById(inputId);
    if (!input) {
        return;
    }

    const visible = input.type === 'password';
    input.type = visible ? 'text' : 'password';
    button.textContent = visible ? 'Hide' : 'Show';
}
