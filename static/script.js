// ============================================================
// ФУНКЦИИ ДЛЯ ДАШБОРДА (dashboard.html)
// ============================================================

function changeYear() {
    const year = document.getElementById('yearSelect').value;
    let dept = document.getElementById('departmentSelect').value;
    // Если селект скрыт (для начальника цеха), используем значение из hidden input
    if (document.getElementById('departmentSelect').tagName === 'INPUT') {
        dept = document.getElementById('departmentSelect').value;
    }
    window.location.href = `/dashboard?year=${year}&department_id=${dept}`;
}

function changePeriod() {
    const period = document.getElementById('monthSelect').value;
    let dept = document.getElementById('departmentSelect').value;
    if (document.getElementById('departmentSelect').tagName === 'INPUT') {
        dept = document.getElementById('departmentSelect').value;
    }
    const [year, month] = period.split('-');
    window.location.href = `/dashboard?year=${year}&month=${month}&department_id=${dept}`;
}

function changeDepartment() {
    const year = document.getElementById('yearSelect').value;
    const period = document.getElementById('monthSelect').value;
    const [selectedYear, selectedMonth] = period.split('-');
    let dept = document.getElementById('departmentSelect').value;
    if (document.getElementById('departmentSelect').tagName === 'INPUT') {
        dept = document.getElementById('departmentSelect').value;
    }
    window.location.href = `/dashboard?year=${year}&month=${selectedMonth}&department_id=${dept}`;
}

function syncFiltersFromURL() {
    const params = new URLSearchParams(window.location.search);
    const year = params.get('year');
    const month = params.get('month');
    const dept = params.get('department_id');

    if (year) {
        const yearSelect = document.getElementById('yearSelect');
        if (yearSelect && yearSelect.querySelector(`option[value="${year}"]`)) {
            yearSelect.value = year;
        }
    }
    if (month && year) {
        const monthSelect = document.getElementById('monthSelect');
        if (monthSelect) {
            const targetValue = `${year}-${month}`;
            for (let i = 0; i < monthSelect.options.length; i++) {
                if (monthSelect.options[i].value === targetValue) {
                    monthSelect.options[i].selected = true;
                    break;
                }
            }
        }
    }
    if (dept) {
        const deptSelect = document.getElementById('departmentSelect');
        if (deptSelect) {
            if (deptSelect.tagName === 'SELECT' && deptSelect.querySelector(`option[value="${dept}"]`)) {
                deptSelect.value = dept;
            } else if (deptSelect.tagName === 'INPUT') {
                deptSelect.value = dept;
            }
        }
    }
}

// ============================================================
// ФУНКЦИИ ДЛЯ РАЗВЕРТКИ (level2.html, level3.html)
// ============================================================

async function toggleDetails(element) {
    const row = element.closest('tr');
    const detailsRow = row.nextElementSibling;
    if (!detailsRow.classList.contains('details-row')) return;

    const isExpanded = detailsRow.style.display !== 'none';
    if (isExpanded) {
        detailsRow.style.display = 'none';
        element.textContent = '➕';
    } else {
        detailsRow.style.display = 'table-row';
        element.textContent = '➖';

        const detailsBody = detailsRow.querySelector('.details-body');
        if (!detailsRow.dataset.loaded && detailsBody.querySelector('.department-data') === null) {
            detailsRow.dataset.loaded = 'true';
            const componentCode = row.dataset.componentCode;
            const componentType = row.dataset.componentType;
            const year = parseInt(document.body.dataset.year);
            const month = parseInt(document.body.dataset.month);
            // Получаем department_id из data-атрибута body или из сессии (на сервере)
            const dept = document.body.dataset.departmentId || '';

            try {
                const response = await fetch(`/api/level2_details?type=${componentType}&component_code=${componentCode}&year=${year}&month=${month}`);
                const data = await response.json();
                if (data.length > 0) {
                    let html = '';
                    for (const item of data) {
                        html += `<tr class="department-data"><td>${item.department_name}</td><td>${item.value}</td></tr>`;
                    }
                    detailsBody.innerHTML = html;
                } else {
                    detailsBody.innerHTML = '<tr><td colspan="2" class="text-muted">Нет данных по подразделениям</td></tr>';
                }
            } catch (error) {
                detailsBody.innerHTML = '<tr><td colspan="2" class="text-danger">Ошибка загрузки данных</td></tr>';
            }
        }
    }
}

// ============================================================
// ФУНКЦИИ ДЛЯ ГРАФИКОВ (dashboard.html)
// ============================================================

function initRevenueChart(labels, data) {
    if (!labels || !data || data.length === 0) return;
    const ctx = document.getElementById('revenueChart');
    if (!ctx) return;
    new Chart(ctx, {
        type: 'line',
        data: {
            labels: labels,
            datasets: [{
                label: 'Выручка (руб.)',
                data: data,
                borderColor: '#28a745',
                backgroundColor: 'rgba(40, 167, 69, 0.1)',
                tension: 0.3,
                fill: true
            }]
        },
        options: { responsive: true, maintainAspectRatio: true }
    });
}

function initCostChart(labels, data) {
    if (!labels || !data || data.length === 0) return;
    const ctx = document.getElementById('costChart');
    if (!ctx) return;
    new Chart(ctx, {
        type: 'line',
        data: {
            labels: labels,
            datasets: [{
                label: 'Затраты (руб.)',
                data: data,
                borderColor: '#dc3545',
                backgroundColor: 'rgba(220, 53, 69, 0.1)',
                tension: 0.3,
                fill: true
            }]
        },
        options: { responsive: true, maintainAspectRatio: true }
    });
}

function initStructureChart(labels, values) {
    if (!labels || !values || values.length === 0) return;
    const ctx = document.getElementById('structureChart');
    if (!ctx) return;
    new Chart(ctx, {
        type: 'pie',
        data: {
            labels: labels,
            datasets: [{
                data: values,
                backgroundColor: ['#28a745', '#20c997', '#34ce57', '#40dc8e', '#5aeba6', '#74f2b4']
            }]
        },
        options: { responsive: true }
    });
}
