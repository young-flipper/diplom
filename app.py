from flask import Flask, render_template, request, redirect, url_for, session, jsonify
from database import *
from auth import USERS, login_required

app = Flask(__name__)
app.secret_key = 'your_secret_key_here_change_in_production'


@app.route('/')
def index():
    return redirect(url_for('login'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        if username in USERS and USERS[username]['password'] == password:
            session['user'] = username
            session['role'] = USERS[username]['role']
            session['department_id'] = USERS[username]['department_id']
            session['user_name'] = USERS[username]['name']
            return redirect(url_for('dashboard'))
        return render_template('login.html', error='Неверный логин или пароль')
    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))


@app.route('/dashboard')
@login_required
def dashboard():
    year = request.args.get('year', type=int)
    month = request.args.get('month', type=int)
    department_id = request.args.get('department_id', type=int)

    # Для начальника цеха — принудительно используем его department_id
    if session.get('role') == 'chief':
        department_id = session.get('department_id')
    elif not department_id:
        department_id = session.get('department_id')

    available_years = get_available_years()
    if not year and available_years:
        year = available_years[0]['year']

    all_periods = get_available_periods()
    available_periods = [p for p in all_periods if p['year'] == year]

    if not month and available_periods:
        month = available_periods[0]['month']
    elif not month:
        month = 3

    # Фактические значения
    revenue_total = get_revenue_total(department_id, year, month)
    cost_total = get_cost_total(department_id, year, month)
    unit_cost = get_unit_cost_total(department_id, year, month)

    # Плановые значения
    planned_revenue = get_planned_revenue(department_id, year, month)
    planned_cost = get_planned_cost(department_id, year, month)

    # Отклонения
    revenue_deviation, revenue_dev_percent = get_planned_deviation(revenue_total, planned_revenue)
    cost_deviation, cost_dev_percent = get_planned_deviation(cost_total, planned_cost)

    # Плановый УПЗ
    planned_unit_cost = round((planned_cost / planned_revenue) * 100, 2) if planned_revenue and planned_revenue > 0 else 0

    # Данные для графиков
    revenue_by_months = get_revenue_by_months(department_id, year)
    month_names_revenue = []
    revenue_chart_data = []
    for item in revenue_by_months:
        month_names_revenue.append(f'{item["month"]}.{year}')
        revenue_chart_data.append(item['revenue'])

    cost_by_months = get_cost_by_months(department_id, year)
    month_names_cost = []
    cost_chart_data = []
    for item in cost_by_months:
        month_names_cost.append(f'{item["month"]}.{year}')
        cost_chart_data.append(item['cost'])

    # Получение подразделений с учётом роли
    departments = get_departments(session.get('role'), session.get('department_id'))

    # Для начальника цеха принудительно устанавливаем department_id
    if session.get('role') == 'chief':
        department_id = session.get('department_id')

    return render_template('dashboard.html',
                         revenue_total=revenue_total,
                         cost_total=cost_total,
                         unit_cost=unit_cost,
                         planned_revenue=planned_revenue,
                         planned_cost=planned_cost,
                         planned_unit_cost=planned_unit_cost,
                         revenue_deviation=revenue_deviation,
                         revenue_dev_percent=revenue_dev_percent,
                         cost_deviation=cost_deviation,
                         cost_dev_percent=cost_dev_percent,
                         year=year,
                         month=month,
                         available_years=available_years,
                         available_periods=available_periods,
                         departments=departments,
                         selected_department_id=department_id,
                         user_role=session.get('role'),
                         user_name=session.get('user_name'),
                         revenue_chart_data=revenue_chart_data,
                         month_names_revenue=month_names_revenue,
                         cost_chart_data=cost_chart_data,
                         month_names_cost=month_names_cost)


# ============================================================
# API ДЛЯ ДЕТАЛИЗАЦИИ ПО ПОДРАЗДЕЛЕНИЯМ
# ============================================================

@app.route('/api/level2_details')
@login_required
def level2_details():
    """API для получения детализации компонента уровня 2 по подразделениям"""
    indicator_type = request.args.get('type')
    component_code = request.args.get('component_code')
    year = request.args.get('year', type=int)
    month = request.args.get('month', type=int)

    # Для начальника цеха — принудительно используем его department_id
    if session.get('role') == 'chief':
        department_id = session.get('department_id')
    else:
        department_id = request.args.get('department_id', type=int)

    if not year or not month:
        periods = get_available_periods()
        if periods:
            year = periods[0]['year']
            month = periods[0]['month']

    conn = get_db_connection()
    cur = conn.cursor()
    if indicator_type == 'revenue':
        cur.execute("SELECT id FROM revenue_components WHERE code = %s", [component_code])
    else:
        cur.execute("SELECT id FROM cost_components WHERE code = %s", [component_code])
    row = cur.fetchone()
    cur.close()
    conn.close()

    if not row:
        return jsonify([])

    component_id = row['id']

    conn = get_db_connection()
    cur = conn.cursor()
    if indicator_type == 'revenue':
        cur.execute("SELECT EXISTS (SELECT 1 FROM revenue_components WHERE parent_id = %s)", [component_id])
    else:
        cur.execute("SELECT EXISTS (SELECT 1 FROM cost_components WHERE parent_id = %s)", [component_id])
    has_children = cur.fetchone()['exists']
    cur.close()
    conn.close()

    if indicator_type == 'revenue':
        if has_children:
            details = get_revenue_level2_by_departments_aggregated(component_code, year, month)
        else:
            details = get_revenue_level2_by_departments(component_code, year, month)
    else:
        if has_children:
            details = get_cost_level2_by_departments_aggregated(component_code, year, month)
        else:
            details = get_cost_level2_by_departments(component_code, year, month)

    result = []
    for d in details:
        value = d['value']
        # Автоформатирование из рублей в тыс./млн./млрд.
        if value >= 1000000000:
            formatted_value = f"{value / 1000000000:.2f} млрд. руб."
        elif value >= 1000000:
            formatted_value = f"{value / 1000000:.2f} млн. руб."
        elif value >= 1000:
            formatted_value = f"{value / 1000:.2f} тыс. руб."
        else:
            formatted_value = f"{value:,.0f}".replace(",", " ") + " руб."

        result.append({
            'department_name': d['department_name'],
            'value': formatted_value
        })

    return jsonify(result)


@app.route('/api/level3_details')
@login_required
def level3_details():
    """API для получения детализации компонента уровня 3 по подразделениям"""
    indicator_type = request.args.get('type')
    component_code = request.args.get('component_code')
    year = request.args.get('year', type=int)
    month = request.args.get('month', type=int)

    # Для начальника цеха — принудительно используем его department_id
    if session.get('role') == 'chief':
        department_id = session.get('department_id')
    else:
        department_id = request.args.get('department_id', type=int)

    if not year or not month:
        periods = get_available_periods()
        if periods:
            year = periods[0]['year']
            month = periods[0]['month']

    if indicator_type == 'revenue':
        details = get_revenue_level3_by_departments(component_code, year, month)
    else:
        details = get_cost_level3_by_departments(component_code, year, month)

    result = []
    for d in details:
        value = d['value']
        # Автоформатирование из рублей в тыс./млн./млрд.
        if value >= 1000000000:
            formatted_value = f"{value / 1000000000:.2f} млрд. руб."
        elif value >= 1000000:
            formatted_value = f"{value / 1000000:.2f} млн. руб."
        elif value >= 1000:
            formatted_value = f"{value / 1000:.2f} тыс. руб."
        else:
            formatted_value = f"{value:,.0f}".replace(",", " ") + " руб."

        result.append({
            'department_name': d['department_name'],
            'value': formatted_value
        })

    return jsonify(result)


# ============================================================
# ВЫРУЧКА
# ============================================================

@app.route('/revenue/level1')
@login_required
def revenue_level1():
    year = request.args.get('year', type=int)
    month = request.args.get('month', type=int)
    department_id = request.args.get('department_id', type=int)

    # Для начальника цеха — принудительно используем его department_id
    if session.get('role') == 'chief':
        department_id = session.get('department_id')
    elif not department_id:
        department_id = session.get('department_id')

    if not year or not month:
        periods = get_available_periods()
        if periods:
            year = periods[0]['year']
            month = periods[0]['month']

    components = get_revenue_level1(department_id, year, month)
    total = get_revenue_total(department_id, year, month)

    return render_template('revenue_level1.html',
                         components=components,
                         total=total,
                         year=year,
                         month=month,
                         title='Компоненты выручки 1-го уровня',
                         back_url='/dashboard',
                         selected_department_id=department_id)


@app.route('/revenue/level2')
@login_required
def revenue_level2():
    year = request.args.get('year', type=int)
    month = request.args.get('month', type=int)
    parent_code = request.args.get('parent')
    department_id = request.args.get('department_id', type=int)

    level1_parent = parent_code

    # Для начальника цеха — принудительно используем его department_id
    if session.get('role') == 'chief':
        department_id = session.get('department_id')
    elif not department_id:
        department_id = session.get('department_id')

    if not year or not month:
        periods = get_available_periods()
        if periods:
            year = periods[0]['year']
            month = periods[0]['month']

    components = get_revenue_level2(department_id, year, month, parent_code)
    total = get_revenue_total(department_id, year, month)

    # Получаем имя родительского компонента для отображения в шапке
    parent_name = None
    if parent_code:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT name FROM revenue_components WHERE code = %s", [parent_code])
        row = cur.fetchone()
        if row:
            parent_name = row['name']
        cur.close()
        conn.close()

    return render_template('revenue_level2.html',
                         components=components,
                         total=total,
                         year=year,
                         month=month,
                         title='Компоненты выручки 2-го уровня',
                         back_url='/revenue/level1',
                         selected_department_id=department_id,
                         user_role=session.get('role'),
                         parent_code=parent_code,
                         parent_name=parent_name,
                         level1_parent=level1_parent)


@app.route('/revenue/level3')
@login_required
def revenue_level3():
    year = request.args.get('year', type=int)
    month = request.args.get('month', type=int)
    parent_code = request.args.get('parent')
    level1_parent = request.args.get('level1_parent')
    department_id = request.args.get('department_id', type=int)

    # Для начальника цеха — принудительно используем его department_id
    if session.get('role') == 'chief':
        department_id = session.get('department_id')
    elif not department_id:
        department_id = session.get('department_id')

    if not year or not month:
        periods = get_available_periods()
        if periods:
            year = periods[0]['year']
            month = periods[0]['month']

    components = get_revenue_level3(department_id, year, month, parent_code)
    total = get_revenue_total(department_id, year, month)

    # Получаем имя родительского компонента для отображения
    parent_name = None
    if parent_code:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT name FROM revenue_components WHERE code = %s", [parent_code])
        row = cur.fetchone()
        if row:
            parent_name = row['name']
        cur.close()
        conn.close()

    return render_template('revenue_level3.html',
                         components=components,
                         total=total,
                         year=year,
                         month=month,
                         title='Компоненты выручки 3-го уровня (детализация)',
                         back_url='/revenue/level2',
                         parent_code=parent_code,
                         parent_name=parent_name,
                         level1_parent=level1_parent,
                         user_role=session.get('role'),
                         selected_department_id=department_id)


# ============================================================
# ЗАТРАТЫ
# ============================================================

@app.route('/cost/level1')
@login_required
def cost_level1():
    year = request.args.get('year', type=int)
    month = request.args.get('month', type=int)
    department_id = request.args.get('department_id', type=int)

    # Для начальника цеха — принудительно используем его department_id
    if session.get('role') == 'chief':
        department_id = session.get('department_id')
    elif not department_id:
        department_id = session.get('department_id')

    if not year or not month:
        periods = get_available_periods()
        if periods:
            year = periods[0]['year']
            month = periods[0]['month']

    components = get_cost_level1(department_id, year, month)
    total = get_cost_total(department_id, year, month)

    return render_template('cost_level1.html',
                         components=components,
                         total=total,
                         year=year,
                         month=month,
                         title='Компоненты затрат 1-го уровня',
                         back_url='/dashboard',
                         selected_department_id=department_id)


@app.route('/cost/level2')
@login_required
def cost_level2():
    year = request.args.get('year', type=int)
    month = request.args.get('month', type=int)
    parent_code = request.args.get('parent')
    department_id = request.args.get('department_id', type=int)

    level1_parent = parent_code

    # Для начальника цеха — принудительно используем его department_id
    if session.get('role') == 'chief':
        department_id = session.get('department_id')
    elif not department_id:
        department_id = session.get('department_id')

    if not year or not month:
        periods = get_available_periods()
        if periods:
            year = periods[0]['year']
            month = periods[0]['month']

    components = get_cost_level2(department_id, year, month, parent_code)
    total = get_cost_total(department_id, year, month)

    # Получаем имя родительского компонента для отображения в шапке
    parent_name = None
    if parent_code:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT name FROM cost_components WHERE code = %s", [parent_code])
        row = cur.fetchone()
        if row:
            parent_name = row['name']
        cur.close()
        conn.close()

    return render_template('cost_level2.html',
                         components=components,
                         total=total,
                         year=year,
                         month=month,
                         title='Компоненты затрат 2-го уровня',
                         back_url='/cost/level1',
                         selected_department_id=department_id,
                         user_role=session.get('role'),
                         parent_code=parent_code,
                         parent_name=parent_name,
                         level1_parent=level1_parent)


@app.route('/cost/level3')
@login_required
def cost_level3():
    year = request.args.get('year', type=int)
    month = request.args.get('month', type=int)
    parent_code = request.args.get('parent')
    level1_parent = request.args.get('level1_parent')
    department_id = request.args.get('department_id', type=int)

    # Для начальника цеха — принудительно используем его department_id
    if session.get('role') == 'chief':
        department_id = session.get('department_id')
    elif not department_id:
        department_id = session.get('department_id')

    if not year or not month:
        periods = get_available_periods()
        if periods:
            year = periods[0]['year']
            month = periods[0]['month']

    components = get_cost_level3(department_id, year, month, parent_code)
    total = get_cost_total(department_id, year, month)
    has_level3 = len(components) > 0

    # Получаем имя родительского компонента для отображения
    parent_name = None
    if parent_code:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT name FROM cost_components WHERE code = %s", [parent_code])
        row = cur.fetchone()
        if row:
            parent_name = row['name']
        cur.close()
        conn.close()

    return render_template('cost_level3.html',
                         components=components,
                         total=total,
                         year=year,
                         month=month,
                         title='Компоненты затрат 3-го уровня (детализация)',
                         back_url='/cost/level2',
                         has_level3=has_level3,
                         parent_code=parent_code,
                         parent_name=parent_name,
                         level1_parent=level1_parent,
                         user_role=session.get('role'),
                         selected_department_id=department_id)


# ============================================================
# УДЕЛЬНЫЕ ЗАТРАТЫ (УПЗ)
# ============================================================

@app.route('/unit_cost/level1')
@login_required
def unit_cost_level1():
    year = request.args.get('year', type=int)
    month = request.args.get('month', type=int)
    department_id = request.args.get('department_id', type=int)

    # Для начальника цеха — принудительно используем его department_id
    if session.get('role') == 'chief':
        department_id = session.get('department_id')
    elif not department_id:
        department_id = session.get('department_id')

    if not year or not month:
        periods = get_available_periods()
        if periods:
            year = periods[0]['year']
            month = periods[0]['month']

    components = get_unit_cost_level1(department_id, year, month)
    total = get_unit_cost_total(department_id, year, month)

    return render_template('unit_cost_level1.html',
                         components=components,
                         total=total,
                         year=year,
                         month=month,
                         title='УПЗ - компоненты 1-го уровня',
                         back_url='/dashboard',
                         selected_department_id=department_id)


@app.route('/unit_cost/level2')
@login_required
def unit_cost_level2():
    year = request.args.get('year', type=int)
    month = request.args.get('month', type=int)
    parent_code = request.args.get('parent')
    department_id = request.args.get('department_id', type=int)

    # Для начальника цеха — принудительно используем его department_id
    if session.get('role') == 'chief':
        department_id = session.get('department_id')
    elif not department_id:
        department_id = session.get('department_id')

    if not year or not month:
        periods = get_available_periods()
        if periods:
            year = periods[0]['year']
            month = periods[0]['month']

    components = get_unit_cost_level2(department_id, year, month, parent_code)
    total = get_unit_cost_total(department_id, year, month)

    return render_template('unit_cost_level2.html',
                         components=components,
                         total=total,
                         year=year,
                         month=month,
                         title='УПЗ - компоненты 2-го уровня',
                         back_url='/unit_cost/level1',
                         selected_department_id=department_id,
                         parent_code=parent_code)


@app.route('/unit_cost/level3')
@login_required
def unit_cost_level3():
    year = request.args.get('year', type=int)
    month = request.args.get('month', type=int)
    parent_code = request.args.get('parent')
    level1_parent = request.args.get('level1_parent')
    department_id = request.args.get('department_id', type=int)

    # Для начальника цеха — принудительно используем его department_id
    if session.get('role') == 'chief':
        department_id = session.get('department_id')
    elif not department_id:
        department_id = session.get('department_id')

    if not year or not month:
        periods = get_available_periods()
        if periods:
            year = periods[0]['year']
            month = periods[0]['month']

    components = get_unit_cost_level3(department_id, year, month, parent_code)
    total = get_unit_cost_total(department_id, year, month)
    has_level3 = len(components) > 0

    return render_template('unit_cost_level3.html',
                         components=components,
                         total=total,
                         year=year,
                         month=month,
                         title='УПЗ - компоненты 3-го уровня (детализация)',
                         back_url='/unit_cost/level2',
                         has_level3=has_level3,
                         parent_code=parent_code,
                         level1_parent=level1_parent,
                         selected_department_id=department_id)


# ============================================================
# ФИЛЬТРЫ ДЛЯ ШАБЛОНОВ
# ============================================================

@app.template_filter('format_rub')
def format_rub(value):
    """Форматирует число в рубли (целое число с пробелами)"""
    if value is None:
        return "0 ₽"
    rounded = int(round(value))
    formatted = f"{rounded:,}".replace(",", " ")
    return f"{formatted} ₽"


@app.template_filter('format_original')
def format_original(value, unit=None):
    """Форматирует число из рублей в удобные единицы (тыс./млн./млрд.)"""
    if value is None:
        return "0"

    def format_number(num):
        # всегда показываем 2 знака после запятой
        return f"{num:.2f}".rstrip('0').rstrip('.')

    abs_value = abs(value)
    if abs_value >= 1000000000:  # 1 млрд
        return f"{format_number(value / 1000000000)} млрд. руб."
    elif abs_value >= 1000000:   # 1 млн
        return f"{format_number(value / 1000000)} млн. руб."
    elif abs_value >= 1000:      # 1 тыс
        return f"{format_number(value / 1000)} тыс. руб."
    else:
        return f"{format_number(value)} руб."


@app.template_filter('month_name')
def month_name(month_num):
    """Преобразует номер месяца в название на русском"""
    months = {
        1: 'Январь',
        2: 'Февраль',
        3: 'Март',
        4: 'Апрель',
        5: 'Май',
        6: 'Июнь',
        7: 'Июль',
        8: 'Август',
        9: 'Сентябрь',
        10: 'Октябрь',
        11: 'Ноябрь',
        12: 'Декабрь'
    }
    return months.get(month_num, str(month_num))


if __name__ == '__main__':
    app.run(debug=True)
