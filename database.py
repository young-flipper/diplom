import psycopg
from psycopg.rows import dict_row

DB_CONFIG = {
    'host': 'localhost',
    'dbname': 'diplom',
    'user': 'postgres',
    'password': 'postgres',
    'port': 5432
}

def get_db_connection():
    return psycopg.connect(**DB_CONFIG, row_factory=dict_row)


# ============================================================
# ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# ============================================================

def get_available_periods():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT DISTINCT year, month FROM revenue_values ORDER BY year DESC, month DESC")
    result = cur.fetchall()
    cur.close()
    conn.close()
    return result


def get_available_years():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT DISTINCT year FROM revenue_values ORDER BY year DESC")
    result = cur.fetchall()
    cur.close()
    conn.close()
    return result


def get_departments(user_role=None, user_department_id=None):
    """Получение списка подразделений с учётом роли пользователя"""
    conn = get_db_connection()
    cur = conn.cursor()

    if user_role == 'chief':
        cur.execute("SELECT id, name FROM departments WHERE id = %s ORDER BY id", [user_department_id])
    else:
        cur.execute("SELECT id, name FROM departments ORDER BY id")

    result = cur.fetchall()
    cur.close()
    conn.close()
    return result


def get_revenue_by_months(department_id=None, year=None):
    """Получение выручки по месяцам за указанный год"""
    conn = get_db_connection()
    cur = conn.cursor()

    if department_id and has_children(department_id):
        child_departments = get_all_child_departments(department_id)
        if child_departments:
            placeholders = ','.join(['%s'] * len(child_departments))
            query = f"""
                SELECT
                    rv.month,
                    COALESCE(SUM(rv.value), 0) as revenue
                FROM revenue_values rv
                JOIN revenue_components rc ON rv.component_id = rc.id
                WHERE rc.level = 3
                    AND rv.year = %s
                    AND rv.department_id IN ({placeholders})
                GROUP BY rv.month
                ORDER BY rv.month
            """
            params = [year] + child_departments
            cur.execute(query, params)
        else:
            cur.close()
            conn.close()
            return []
    elif department_id:
        query = """
            SELECT
                rv.month,
                COALESCE(SUM(rv.value), 0) as revenue
            FROM revenue_values rv
            JOIN revenue_components rc ON rv.component_id = rc.id
            WHERE rc.level = 3
                AND rv.year = %s
                AND rv.department_id = %s
            GROUP BY rv.month
            ORDER BY rv.month
        """
        cur.execute(query, [year, department_id])
    else:
        query = """
            SELECT
                rv.month,
                COALESCE(SUM(rv.value), 0) as revenue
            FROM revenue_values rv
            JOIN revenue_components rc ON rv.component_id = rc.id
            WHERE rc.level = 3
                AND rv.year = %s
            GROUP BY rv.month
            ORDER BY rv.month
        """
        cur.execute(query, [year])

    result = cur.fetchall()
    cur.close()
    conn.close()
    return result


def get_cost_by_months(department_id=None, year=None):
    """Получение затрат по месяцам за указанный год"""
    conn = get_db_connection()
    cur = conn.cursor()

    if department_id and has_children(department_id):
        child_departments = get_all_child_departments(department_id)
        if child_departments:
            placeholders = ','.join(['%s'] * len(child_departments))
            query = f"""
                SELECT
                    cv.month,
                    COALESCE(SUM(cv.value), 0) as cost
                FROM cost_values cv
                JOIN cost_components cc ON cv.component_id = cc.id
                WHERE NOT EXISTS (SELECT 1 FROM cost_components child WHERE child.parent_id = cc.id)
                    AND cv.year = %s
                    AND cv.department_id IN ({placeholders})
                GROUP BY cv.month
                ORDER BY cv.month
            """
            params = [year] + child_departments
            cur.execute(query, params)
        else:
            cur.close()
            conn.close()
            return []
    elif department_id:
        query = """
            SELECT
                cv.month,
                COALESCE(SUM(cv.value), 0) as cost
            FROM cost_values cv
            JOIN cost_components cc ON cv.component_id = cc.id
            WHERE NOT EXISTS (SELECT 1 FROM cost_components child WHERE child.parent_id = cc.id)
                AND cv.year = %s
                AND cv.department_id = %s
            GROUP BY cv.month
            ORDER BY cv.month
        """
        cur.execute(query, [year, department_id])
    else:
        query = """
            SELECT
                cv.month,
                COALESCE(SUM(cv.value), 0) as cost
            FROM cost_values cv
            JOIN cost_components cc ON cv.component_id = cc.id
            WHERE NOT EXISTS (SELECT 1 FROM cost_components child WHERE child.parent_id = cc.id)
                AND cv.year = %s
            GROUP BY cv.month
            ORDER BY cv.month
        """
        cur.execute(query, [year])

    result = cur.fetchall()
    cur.close()
    conn.close()
    return result


# ============================================================
# ВЫРУЧКА
# ============================================================

def get_revenue_total(department_id=None, year=None, month=None):
    """Общая выручка (уровень 1) — в рублях"""
    conn = get_db_connection()
    cur = conn.cursor()

    if department_id == 1:
        child_departments = get_all_child_departments(department_id)
        if child_departments:
            placeholders = ','.join(['%s'] * len(child_departments))
            query = f"""
                SELECT COALESCE(SUM(rv.value), 0) as total
                FROM revenue_values rv
                JOIN revenue_components rc ON rv.component_id = rc.id
                WHERE rc.level = 3
                    AND rv.year = %s AND rv.month = %s
                    AND rv.department_id IN ({placeholders})
            """
            params = [year, month] + child_departments
            cur.execute(query, params)
        else:
            return 0
    elif department_id:
        query = """
            SELECT COALESCE(SUM(rv.value), 0) as total
            FROM revenue_values rv
            JOIN revenue_components rc ON rv.component_id = rc.id
            WHERE rc.level = 3
                AND rv.year = %s AND rv.month = %s
                AND rv.department_id = %s
        """
        cur.execute(query, [year, month, department_id])
    else:
        query = """
            SELECT COALESCE(SUM(rv.value), 0) as total
            FROM revenue_values rv
            JOIN revenue_components rc ON rv.component_id = rc.id
            WHERE rc.level = 3
                AND rv.year = %s AND rv.month = %s
        """
        cur.execute(query, [year, month])

    result = cur.fetchone()
    cur.close()
    conn.close()
    return result['total'] if result else 0


def get_revenue_level1(department_id=None, year=None, month=None):
    """Компоненты уровня 1 — в рублях (сумма всех дочерних компонентов)"""
    conn = get_db_connection()
    cur = conn.cursor()

    if department_id == 1:
        child_departments = get_all_child_departments(department_id)
        if child_departments:
            placeholders = ','.join(['%s'] * len(child_departments))
            query = f"""
                SELECT
                    rc.id,
                    rc.code,
                    rc.name,
                    rc.unit,
                    COALESCE(SUM(rv.value), 0) as value
                FROM revenue_components rc
                LEFT JOIN revenue_components level2 ON level2.parent_id = rc.id
                LEFT JOIN revenue_components level3 ON level3.parent_id = level2.id
                LEFT JOIN revenue_values rv ON (rv.component_id = level2.id OR rv.component_id = level3.id)
                    AND rv.year = %s AND rv.month = %s
                    AND rv.department_id IN ({placeholders})
                WHERE rc.level = 1
                GROUP BY rc.id, rc.code, rc.name, rc.unit
                ORDER BY rc.name
            """
            params = [year, month] + child_departments
            cur.execute(query, params)
        else:
            cur.close()
            conn.close()
            return []
    elif department_id:
        query = """
            SELECT
                rc.id,
                rc.code,
                rc.name,
                rc.unit,
                COALESCE(SUM(rv.value), 0) as value
            FROM revenue_components rc
            LEFT JOIN revenue_components level2 ON level2.parent_id = rc.id
            LEFT JOIN revenue_components level3 ON level3.parent_id = level2.id
            LEFT JOIN revenue_values rv ON (rv.component_id = level2.id OR rv.component_id = level3.id)
                AND rv.year = %s AND rv.month = %s
                AND rv.department_id = %s
            WHERE rc.level = 1
            GROUP BY rc.id, rc.code, rc.name, rc.unit
            ORDER BY rc.name
        """
        cur.execute(query, [year, month, department_id])
    else:
        query = """
            SELECT
                rc.id,
                rc.code,
                rc.name,
                rc.unit,
                COALESCE(SUM(rv.value), 0) as value
            FROM revenue_components rc
            LEFT JOIN revenue_components level2 ON level2.parent_id = rc.id
            LEFT JOIN revenue_components level3 ON level3.parent_id = level2.id
            LEFT JOIN revenue_values rv ON (rv.component_id = level2.id OR rv.component_id = level3.id)
                AND rv.year = %s AND rv.month = %s
            WHERE rc.level = 1
            GROUP BY rc.id, rc.code, rc.name, rc.unit
            ORDER BY rc.name
        """
        cur.execute(query, [year, month])

    result = cur.fetchall()
    cur.close()
    conn.close()
    return result


def get_revenue_level2(department_id=None, year=None, month=None, parent_code=None):
    """Компоненты уровня 2 — если parent_code указан, показываем только детей этого компонента"""
    conn = get_db_connection()
    cur = conn.cursor()

    # Если передан parent_code, получаем id родительского компонента
    parent_id = None
    if parent_code:
        cur.execute("SELECT id FROM revenue_components WHERE code = %s", [parent_code])
        result = cur.fetchone()
        if result:
            parent_id = result['id']

    if not department_id:
        # Базовый запрос для всех компонентов уровня 2
        if parent_id:
            query = """
                WITH child_values AS (
                    SELECT
                        rc.parent_id,
                        rv.value,
                        rc.unit
                    FROM revenue_values rv
                    JOIN revenue_components rc ON rv.component_id = rc.id
                    WHERE rv.year = %s AND rv.month = %s
                ),
                self_values AS (
                    SELECT
                        rc.id,
                        rv.value,
                        rc.unit
                    FROM revenue_values rv
                    JOIN revenue_components rc ON rv.component_id = rc.id
                    WHERE rv.year = %s AND rv.month = %s
                )
                SELECT
                    rc.id,
                    rc.code,
                    rc.name,
                    rc.parent_id,
                    CASE
                        WHEN MAX(cv.unit) IS NOT NULL THEN MAX(cv.unit)
                        WHEN MAX(sv.unit) IS NOT NULL THEN MAX(sv.unit)
                        ELSE 'руб.'
                    END as unit,
                    COALESCE(SUM(cv.value), 0) + COALESCE(SUM(sv.value), 0) as value,
                    EXISTS (SELECT 1 FROM revenue_components child WHERE child.parent_id = rc.id) as has_children
                FROM revenue_components rc
                LEFT JOIN child_values cv ON cv.parent_id = rc.id
                LEFT JOIN self_values sv ON sv.id = rc.id
                WHERE rc.level = 2 AND rc.parent_id = %s
                GROUP BY rc.id, rc.code, rc.name, rc.parent_id
                ORDER BY rc.name
            """
            cur.execute(query, [year, month, year, month, parent_id])
        else:
            query = """
                WITH child_values AS (
                    SELECT
                        rc.parent_id,
                        rv.value,
                        rc.unit
                    FROM revenue_values rv
                    JOIN revenue_components rc ON rv.component_id = rc.id
                    WHERE rv.year = %s AND rv.month = %s
                ),
                self_values AS (
                    SELECT
                        rc.id,
                        rv.value,
                        rc.unit
                    FROM revenue_values rv
                    JOIN revenue_components rc ON rv.component_id = rc.id
                    WHERE rv.year = %s AND rv.month = %s
                )
                SELECT
                    rc.id,
                    rc.code,
                    rc.name,
                    rc.parent_id,
                    CASE
                        WHEN MAX(cv.unit) IS NOT NULL THEN MAX(cv.unit)
                        WHEN MAX(sv.unit) IS NOT NULL THEN MAX(sv.unit)
                        ELSE 'руб.'
                    END as unit,
                    COALESCE(SUM(cv.value), 0) + COALESCE(SUM(sv.value), 0) as value,
                    EXISTS (SELECT 1 FROM revenue_components child WHERE child.parent_id = rc.id) as has_children
                FROM revenue_components rc
                LEFT JOIN child_values cv ON cv.parent_id = rc.id
                LEFT JOIN self_values sv ON sv.id = rc.id
                WHERE rc.level = 2
                GROUP BY rc.id, rc.code, rc.name, rc.parent_id
                ORDER BY rc.name
            """
            cur.execute(query, [year, month, year, month])
    elif department_id and has_children(department_id):
        child_departments = get_all_child_departments(department_id)
        if child_departments:
            placeholders = ','.join(['%s'] * len(child_departments))
            if parent_id:
                query = f"""
                    WITH child_values AS (
                        SELECT
                            rc.parent_id,
                            rv.value,
                            rc.unit
                        FROM revenue_values rv
                        JOIN revenue_components rc ON rv.component_id = rc.id
                        WHERE rv.year = %s AND rv.month = %s
                            AND rv.department_id IN ({placeholders})
                    ),
                    self_values AS (
                        SELECT
                            rc.id,
                            rv.value,
                            rc.unit
                        FROM revenue_values rv
                        JOIN revenue_components rc ON rv.component_id = rc.id
                        WHERE rv.year = %s AND rv.month = %s
                            AND rv.department_id IN ({placeholders})
                    )
                    SELECT
                        rc.id,
                        rc.code,
                        rc.name,
                        rc.parent_id,
                        CASE
                            WHEN MAX(cv.unit) IS NOT NULL THEN MAX(cv.unit)
                            WHEN MAX(sv.unit) IS NOT NULL THEN MAX(sv.unit)
                            ELSE 'руб.'
                        END as unit,
                        COALESCE(SUM(cv.value), 0) + COALESCE(SUM(sv.value), 0) as value,
                        EXISTS (SELECT 1 FROM revenue_components child WHERE child.parent_id = rc.id) as has_children
                    FROM revenue_components rc
                    LEFT JOIN child_values cv ON cv.parent_id = rc.id
                    LEFT JOIN self_values sv ON sv.id = rc.id
                    WHERE rc.level = 2 AND rc.parent_id = %s
                    GROUP BY rc.id, rc.code, rc.name, rc.parent_id
                    ORDER BY rc.name
                """
                params = [year, month] + child_departments + [year, month] + child_departments + [parent_id]
                cur.execute(query, params)
            else:
                query = f"""
                    WITH child_values AS (
                        SELECT
                            rc.parent_id,
                            rv.value,
                            rc.unit
                        FROM revenue_values rv
                        JOIN revenue_components rc ON rv.component_id = rc.id
                        WHERE rv.year = %s AND rv.month = %s
                            AND rv.department_id IN ({placeholders})
                    ),
                    self_values AS (
                        SELECT
                            rc.id,
                            rv.value,
                            rc.unit
                        FROM revenue_values rv
                        JOIN revenue_components rc ON rv.component_id = rc.id
                        WHERE rv.year = %s AND rv.month = %s
                            AND rv.department_id IN ({placeholders})
                    )
                    SELECT
                        rc.id,
                        rc.code,
                        rc.name,
                        rc.parent_id,
                        CASE
                            WHEN MAX(cv.unit) IS NOT NULL THEN MAX(cv.unit)
                            WHEN MAX(sv.unit) IS NOT NULL THEN MAX(sv.unit)
                            ELSE 'руб.'
                        END as unit,
                        COALESCE(SUM(cv.value), 0) + COALESCE(SUM(sv.value), 0) as value,
                        EXISTS (SELECT 1 FROM revenue_components child WHERE child.parent_id = rc.id) as has_children
                    FROM revenue_components rc
                    LEFT JOIN child_values cv ON cv.parent_id = rc.id
                    LEFT JOIN self_values sv ON sv.id = rc.id
                    WHERE rc.level = 2
                    GROUP BY rc.id, rc.code, rc.name, rc.parent_id
                    ORDER BY rc.name
                """
                params = [year, month] + child_departments + [year, month] + child_departments
                cur.execute(query, params)
        else:
            cur.close()
            conn.close()
            return []
    else:
        if parent_id:
            query = """
                WITH child_values AS (
                    SELECT
                        rc.parent_id,
                        rv.value,
                        rc.unit
                    FROM revenue_values rv
                    JOIN revenue_components rc ON rv.component_id = rc.id
                    WHERE rv.year = %s AND rv.month = %s
                        AND rv.department_id = %s
                ),
                self_values AS (
                    SELECT
                        rc.id,
                        rv.value,
                        rc.unit
                    FROM revenue_values rv
                    JOIN revenue_components rc ON rv.component_id = rc.id
                    WHERE rv.year = %s AND rv.month = %s
                        AND rv.department_id = %s
                )
                SELECT
                    rc.id,
                    rc.code,
                    rc.name,
                    rc.parent_id,
                    CASE
                        WHEN MAX(cv.unit) IS NOT NULL THEN MAX(cv.unit)
                        WHEN MAX(sv.unit) IS NOT NULL THEN MAX(sv.unit)
                        ELSE 'руб.'
                    END as unit,
                    COALESCE(SUM(cv.value), 0) + COALESCE(SUM(sv.value), 0) as value,
                    EXISTS (SELECT 1 FROM revenue_components child WHERE child.parent_id = rc.id) as has_children
                FROM revenue_components rc
                LEFT JOIN child_values cv ON cv.parent_id = rc.id
                LEFT JOIN self_values sv ON sv.id = rc.id
                WHERE rc.level = 2 AND rc.parent_id = %s
                GROUP BY rc.id, rc.code, rc.name, rc.parent_id
                ORDER BY rc.name
            """
            cur.execute(query, [year, month, department_id, year, month, department_id, parent_id])
        else:
            query = """
                WITH child_values AS (
                    SELECT
                        rc.parent_id,
                        rv.value,
                        rc.unit
                    FROM revenue_values rv
                    JOIN revenue_components rc ON rv.component_id = rc.id
                    WHERE rv.year = %s AND rv.month = %s
                        AND rv.department_id = %s
                ),
                self_values AS (
                    SELECT
                        rc.id,
                        rv.value,
                        rc.unit
                    FROM revenue_values rv
                    JOIN revenue_components rc ON rv.component_id = rc.id
                    WHERE rv.year = %s AND rv.month = %s
                        AND rv.department_id = %s
                )
                SELECT
                    rc.id,
                    rc.code,
                    rc.name,
                    rc.parent_id,
                    CASE
                        WHEN MAX(cv.unit) IS NOT NULL THEN MAX(cv.unit)
                        WHEN MAX(sv.unit) IS NOT NULL THEN MAX(sv.unit)
                        ELSE 'руб.'
                    END as unit,
                    COALESCE(SUM(cv.value), 0) + COALESCE(SUM(sv.value), 0) as value,
                    EXISTS (SELECT 1 FROM revenue_components child WHERE child.parent_id = rc.id) as has_children
                FROM revenue_components rc
                LEFT JOIN child_values cv ON cv.parent_id = rc.id
                LEFT JOIN self_values sv ON sv.id = rc.id
                WHERE rc.level = 2
                GROUP BY rc.id, rc.code, rc.name, rc.parent_id
                ORDER BY rc.name
            """
            cur.execute(query, [year, month, department_id, year, month, department_id])

    result = cur.fetchall()
    cur.close()
    conn.close()
    return result


def get_revenue_level3(department_id=None, year=None, month=None, parent_code=None):
    """Компоненты уровня 3 — сумма каждого компонента по всем подразделениям, в своих единицах"""
    conn = get_db_connection()
    cur = conn.cursor()

    parent_component_id = None
    if parent_code:
        cur.execute("SELECT id FROM revenue_components WHERE code = %s", [parent_code])
        result = cur.fetchone()
        if result:
            parent_component_id = result['id']

    if not department_id:
        if parent_component_id:
            query = """
                SELECT
                    rc.id,
                    rc.code,
                    rc.name,
                    rc.unit,
                    rc.parent_id,
                    COALESCE(SUM(rv.value), 0) as value
                FROM revenue_components rc
                LEFT JOIN revenue_values rv ON rv.component_id = rc.id
                    AND rv.year = %s AND rv.month = %s
                WHERE rc.level = 3
                    AND rc.parent_id = %s
                GROUP BY rc.id, rc.code, rc.name, rc.unit, rc.parent_id
                ORDER BY rc.name
            """
            cur.execute(query, [year, month, parent_component_id])
        else:
            return []
    elif department_id and has_children(department_id):
        child_departments = get_all_child_departments(department_id)
        if child_departments:
            placeholders = ','.join(['%s'] * len(child_departments))
            if parent_component_id:
                query = f"""
                    SELECT
                        rc.id,
                        rc.code,
                        rc.name,
                        rc.unit,
                        rc.parent_id,
                        COALESCE(SUM(rv.value), 0) as value
                    FROM revenue_components rc
                    LEFT JOIN revenue_values rv ON rv.component_id = rc.id
                        AND rv.year = %s AND rv.month = %s
                        AND rv.department_id IN ({placeholders})
                    WHERE rc.level = 3
                        AND rc.parent_id = %s
                    GROUP BY rc.id, rc.code, rc.name, rc.unit, rc.parent_id
                    ORDER BY rc.name
                """
                params = [year, month] + child_departments + [parent_component_id]
            else:
                return []
            cur.execute(query, params)
        else:
            cur.close()
            conn.close()
            return []
    else:
        if parent_component_id:
            query = """
                SELECT
                    rc.id,
                    rc.code,
                    rc.name,
                    rc.unit,
                    rc.parent_id,
                    COALESCE(SUM(rv.value), 0) as value
                FROM revenue_components rc
                LEFT JOIN revenue_values rv ON rv.component_id = rc.id
                    AND rv.year = %s AND rv.month = %s
                    AND rv.department_id = %s
                WHERE rc.level = 3
                    AND rc.parent_id = %s
                GROUP BY rc.id, rc.code, rc.name, rc.unit, rc.parent_id
                ORDER BY rc.name
            """
            cur.execute(query, [year, month, department_id, parent_component_id])
        else:
            return []

    result = cur.fetchall()
    cur.close()
    conn.close()
    return result


# ============================================================
# ЗАТРАТЫ
# ============================================================

def get_cost_total(department_id=None, year=None, month=None):
    """Общие затраты (уровень 1) — в рублях"""
    conn = get_db_connection()
    cur = conn.cursor()

    if department_id == 1:
        child_departments = get_all_child_departments(department_id)
        if child_departments:
            placeholders = ','.join(['%s'] * len(child_departments))
            query = f"""
                SELECT COALESCE(SUM(cv.value), 0) as total
                FROM cost_values cv
                JOIN cost_components cc ON cv.component_id = cc.id
                WHERE NOT EXISTS (SELECT 1 FROM cost_components child WHERE child.parent_id = cc.id)
                    AND cv.year = %s AND cv.month = %s
                    AND cv.department_id IN ({placeholders})
            """
            params = [year, month] + child_departments
            cur.execute(query, params)
        else:
            return 0
    elif department_id:
        query = """
            SELECT COALESCE(SUM(cv.value), 0) as total
            FROM cost_values cv
            JOIN cost_components cc ON cv.component_id = cc.id
            WHERE NOT EXISTS (SELECT 1 FROM cost_components child WHERE child.parent_id = cc.id)
                AND cv.year = %s AND cv.month = %s
                AND cv.department_id = %s
        """
        cur.execute(query, [year, month, department_id])
    else:
        query = """
            SELECT COALESCE(SUM(cv.value), 0) as total
            FROM cost_values cv
            JOIN cost_components cc ON cv.component_id = cc.id
            WHERE NOT EXISTS (SELECT 1 FROM cost_components child WHERE child.parent_id = cc.id)
                AND cv.year = %s AND cv.month = %s
        """
        cur.execute(query, [year, month])

    result = cur.fetchone()
    cur.close()
    conn.close()
    return result['total'] if result else 0


def get_cost_level1(department_id=None, year=None, month=None):
    """Компоненты затрат уровня 1 — в рублях (сумма всех дочерних компонентов)"""
    conn = get_db_connection()
    cur = conn.cursor()

    if department_id == 1:
        child_departments = get_all_child_departments(department_id)
        if child_departments:
            placeholders = ','.join(['%s'] * len(child_departments))
            query = f"""
                SELECT
                    cc.id,
                    cc.code,
                    cc.name,
                    cc.unit,
                    COALESCE(SUM(cv.value), 0) as value
                FROM cost_components cc
                LEFT JOIN cost_components level2 ON level2.parent_id = cc.id
                LEFT JOIN cost_components level3 ON level3.parent_id = level2.id
                LEFT JOIN cost_values cv ON (cv.component_id = level2.id OR cv.component_id = level3.id)
                    AND cv.year = %s AND cv.month = %s
                    AND cv.department_id IN ({placeholders})
                WHERE cc.level = 1
                GROUP BY cc.id, cc.code, cc.name, cc.unit
                ORDER BY cc.name
            """
            params = [year, month] + child_departments
            cur.execute(query, params)
        else:
            cur.close()
            conn.close()
            return []
    elif department_id:
        query = """
            SELECT
                cc.id,
                cc.code,
                cc.name,
                cc.unit,
                COALESCE(SUM(cv.value), 0) as value
            FROM cost_components cc
            LEFT JOIN cost_components level2 ON level2.parent_id = cc.id
            LEFT JOIN cost_components level3 ON level3.parent_id = level2.id
            LEFT JOIN cost_values cv ON (cv.component_id = level2.id OR cv.component_id = level3.id)
                AND cv.year = %s AND cv.month = %s
                AND cv.department_id = %s
            WHERE cc.level = 1
            GROUP BY cc.id, cc.code, cc.name, cc.unit
            ORDER BY cc.name
        """
        cur.execute(query, [year, month, department_id])
    else:
        query = """
            SELECT
                cc.id,
                cc.code,
                cc.name,
                cc.unit,
                COALESCE(SUM(cv.value), 0) as value
            FROM cost_components cc
            LEFT JOIN cost_components level2 ON level2.parent_id = cc.id
            LEFT JOIN cost_components level3 ON level3.parent_id = level2.id
            LEFT JOIN cost_values cv ON (cv.component_id = level2.id OR cv.component_id = level3.id)
                AND cv.year = %s AND cv.month = %s
            WHERE cc.level = 1
            GROUP BY cc.id, cc.code, cc.name, cc.unit
            ORDER BY cc.name
        """
        cur.execute(query, [year, month])

    result = cur.fetchall()
    cur.close()
    conn.close()
    return result


def get_cost_level2(department_id=None, year=None, month=None, parent_code=None):
    """Компоненты затрат уровня 2 — если parent_code указан, показываем только детей этого компонента"""
    conn = get_db_connection()
    cur = conn.cursor()

    # Если передан parent_code, получаем id родительского компонента
    parent_id = None
    if parent_code:
        cur.execute("SELECT id FROM cost_components WHERE code = %s", [parent_code])
        result = cur.fetchone()
        if result:
            parent_id = result['id']

    if not department_id:
        if parent_id:
            query = """
                WITH child_values AS (
                    SELECT
                        cc.parent_id,
                        cv.value,
                        cc.unit
                    FROM cost_values cv
                    JOIN cost_components cc ON cv.component_id = cc.id
                    WHERE cv.year = %s AND cv.month = %s
                ),
                self_values AS (
                    SELECT
                        cc.id,
                        cv.value,
                        cc.unit
                    FROM cost_values cv
                    JOIN cost_components cc ON cv.component_id = cc.id
                    WHERE cv.year = %s AND cv.month = %s
                )
                SELECT
                    rc.id,
                    rc.code,
                    rc.name,
                    rc.parent_id,
                    CASE
                        WHEN MAX(cv.unit) IS NOT NULL THEN MAX(cv.unit)
                        WHEN MAX(sv.unit) IS NOT NULL THEN MAX(sv.unit)
                        ELSE 'руб.'
                    END as unit,
                    COALESCE(SUM(cv.value), 0) + COALESCE(SUM(sv.value), 0) as value,
                    EXISTS (SELECT 1 FROM cost_components child WHERE child.parent_id = rc.id) as has_children
                FROM cost_components rc
                LEFT JOIN child_values cv ON cv.parent_id = rc.id
                LEFT JOIN self_values sv ON sv.id = rc.id
                WHERE rc.level = 2 AND rc.parent_id = %s
                GROUP BY rc.id, rc.code, rc.name, rc.parent_id
                ORDER BY rc.name
            """
            cur.execute(query, [year, month, year, month, parent_id])
        else:
            query = """
                WITH child_values AS (
                    SELECT
                        cc.parent_id,
                        cv.value,
                        cc.unit
                    FROM cost_values cv
                    JOIN cost_components cc ON cv.component_id = cc.id
                    WHERE cv.year = %s AND cv.month = %s
                ),
                self_values AS (
                    SELECT
                        cc.id,
                        cv.value,
                        cc.unit
                    FROM cost_values cv
                    JOIN cost_components cc ON cv.component_id = cc.id
                    WHERE cv.year = %s AND cv.month = %s
                )
                SELECT
                    rc.id,
                    rc.code,
                    rc.name,
                    rc.parent_id,
                    CASE
                        WHEN MAX(cv.unit) IS NOT NULL THEN MAX(cv.unit)
                        WHEN MAX(sv.unit) IS NOT NULL THEN MAX(sv.unit)
                        ELSE 'руб.'
                    END as unit,
                    COALESCE(SUM(cv.value), 0) + COALESCE(SUM(sv.value), 0) as value,
                    EXISTS (SELECT 1 FROM cost_components child WHERE child.parent_id = rc.id) as has_children
                FROM cost_components rc
                LEFT JOIN child_values cv ON cv.parent_id = rc.id
                LEFT JOIN self_values sv ON sv.id = rc.id
                WHERE rc.level = 2
                GROUP BY rc.id, rc.code, rc.name, rc.parent_id
                ORDER BY rc.name
            """
            cur.execute(query, [year, month, year, month])
    elif department_id and has_children(department_id):
        child_departments = get_all_child_departments(department_id)
        if child_departments:
            placeholders = ','.join(['%s'] * len(child_departments))
            if parent_id:
                query = f"""
                    WITH child_values AS (
                        SELECT
                            cc.parent_id,
                            cv.value,
                            cc.unit
                        FROM cost_values cv
                        JOIN cost_components cc ON cv.component_id = cc.id
                        WHERE cv.year = %s AND cv.month = %s
                            AND cv.department_id IN ({placeholders})
                    ),
                    self_values AS (
                        SELECT
                            cc.id,
                            cv.value,
                            cc.unit
                        FROM cost_values cv
                        JOIN cost_components cc ON cv.component_id = cc.id
                        WHERE cv.year = %s AND cv.month = %s
                            AND cv.department_id IN ({placeholders})
                    )
                    SELECT
                        rc.id,
                        rc.code,
                        rc.name,
                        rc.parent_id,
                        CASE
                            WHEN MAX(cv.unit) IS NOT NULL THEN MAX(cv.unit)
                            WHEN MAX(sv.unit) IS NOT NULL THEN MAX(sv.unit)
                            ELSE 'руб.'
                        END as unit,
                        COALESCE(SUM(cv.value), 0) + COALESCE(SUM(sv.value), 0) as value,
                        EXISTS (SELECT 1 FROM cost_components child WHERE child.parent_id = rc.id) as has_children
                    FROM cost_components rc
                    LEFT JOIN child_values cv ON cv.parent_id = rc.id
                    LEFT JOIN self_values sv ON sv.id = rc.id
                    WHERE rc.level = 2 AND rc.parent_id = %s
                    GROUP BY rc.id, rc.code, rc.name, rc.parent_id
                    ORDER BY rc.name
                """
                params = [year, month] + child_departments + [year, month] + child_departments + [parent_id]
                cur.execute(query, params)
            else:
                query = f"""
                    WITH child_values AS (
                        SELECT
                            cc.parent_id,
                            cv.value,
                            cc.unit
                        FROM cost_values cv
                        JOIN cost_components cc ON cv.component_id = cc.id
                        WHERE cv.year = %s AND cv.month = %s
                            AND cv.department_id IN ({placeholders})
                    ),
                    self_values AS (
                        SELECT
                            cc.id,
                            cv.value,
                            cc.unit
                        FROM cost_values cv
                        JOIN cost_components cc ON cv.component_id = cc.id
                        WHERE cv.year = %s AND cv.month = %s
                            AND cv.department_id IN ({placeholders})
                    )
                    SELECT
                        rc.id,
                        rc.code,
                        rc.name,
                        rc.parent_id,
                        CASE
                            WHEN MAX(cv.unit) IS NOT NULL THEN MAX(cv.unit)
                            WHEN MAX(sv.unit) IS NOT NULL THEN MAX(sv.unit)
                            ELSE 'руб.'
                        END as unit,
                        COALESCE(SUM(cv.value), 0) + COALESCE(SUM(sv.value), 0) as value,
                        EXISTS (SELECT 1 FROM cost_components child WHERE child.parent_id = rc.id) as has_children
                    FROM cost_components rc
                    LEFT JOIN child_values cv ON cv.parent_id = rc.id
                    LEFT JOIN self_values sv ON sv.id = rc.id
                    WHERE rc.level = 2
                    GROUP BY rc.id, rc.code, rc.name, rc.parent_id
                    ORDER BY rc.name
                """
                params = [year, month] + child_departments + [year, month] + child_departments
                cur.execute(query, params)
        else:
            cur.close()
            conn.close()
            return []
    else:
        if parent_id:
            query = """
                WITH child_values AS (
                    SELECT
                        cc.parent_id,
                        cv.value,
                        cc.unit
                    FROM cost_values cv
                    JOIN cost_components cc ON cv.component_id = cc.id
                    WHERE cv.year = %s AND cv.month = %s
                        AND cv.department_id = %s
                ),
                self_values AS (
                    SELECT
                        cc.id,
                        cv.value,
                        cc.unit
                    FROM cost_values cv
                    JOIN cost_components cc ON cv.component_id = cc.id
                    WHERE cv.year = %s AND cv.month = %s
                        AND cv.department_id = %s
                )
                SELECT
                    rc.id,
                    rc.code,
                    rc.name,
                    rc.parent_id,
                    CASE
                        WHEN MAX(cv.unit) IS NOT NULL THEN MAX(cv.unit)
                        WHEN MAX(sv.unit) IS NOT NULL THEN MAX(sv.unit)
                        ELSE 'руб.'
                    END as unit,
                    COALESCE(SUM(cv.value), 0) + COALESCE(SUM(sv.value), 0) as value,
                    EXISTS (SELECT 1 FROM cost_components child WHERE child.parent_id = rc.id) as has_children
                FROM cost_components rc
                LEFT JOIN child_values cv ON cv.parent_id = rc.id
                LEFT JOIN self_values sv ON sv.id = rc.id
                WHERE rc.level = 2 AND rc.parent_id = %s
                GROUP BY rc.id, rc.code, rc.name, rc.parent_id
                ORDER BY rc.name
            """
            cur.execute(query, [year, month, department_id, year, month, department_id, parent_id])
        else:
            query = """
                WITH child_values AS (
                    SELECT
                        cc.parent_id,
                        cv.value,
                        cc.unit
                    FROM cost_values cv
                    JOIN cost_components cc ON cv.component_id = cc.id
                    WHERE cv.year = %s AND cv.month = %s
                        AND cv.department_id = %s
                ),
                self_values AS (
                    SELECT
                        cc.id,
                        cv.value,
                        cc.unit
                    FROM cost_values cv
                    JOIN cost_components cc ON cv.component_id = cc.id
                    WHERE cv.year = %s AND cv.month = %s
                        AND cv.department_id = %s
                )
                SELECT
                    rc.id,
                    rc.code,
                    rc.name,
                    rc.parent_id,
                    CASE
                        WHEN MAX(cv.unit) IS NOT NULL THEN MAX(cv.unit)
                        WHEN MAX(sv.unit) IS NOT NULL THEN MAX(sv.unit)
                        ELSE 'руб.'
                    END as unit,
                    COALESCE(SUM(cv.value), 0) + COALESCE(SUM(sv.value), 0) as value,
                    EXISTS (SELECT 1 FROM cost_components child WHERE child.parent_id = rc.id) as has_children
                FROM cost_components rc
                LEFT JOIN child_values cv ON cv.parent_id = rc.id
                LEFT JOIN self_values sv ON sv.id = rc.id
                WHERE rc.level = 2
                GROUP BY rc.id, rc.code, rc.name, rc.parent_id
                ORDER BY rc.name
            """
            cur.execute(query, [year, month, department_id, year, month, department_id])

    result = cur.fetchall()
    cur.close()
    conn.close()
    return result


def get_cost_level3(department_id=None, year=None, month=None, parent_code=None):
    """Компоненты затрат уровня 3 — сумма каждого компонента по всем подразделениям, в своих единицах"""
    conn = get_db_connection()
    cur = conn.cursor()

    parent_component_id = None
    if parent_code:
        cur.execute("SELECT id FROM cost_components WHERE code = %s", [parent_code])
        result = cur.fetchone()
        if result:
            parent_component_id = result['id']

    if not department_id:
        if parent_component_id:
            query = """
                SELECT
                    cc.id,
                    cc.code,
                    cc.name,
                    cc.unit,
                    cc.parent_id,
                    COALESCE(SUM(cv.value), 0) as value
                FROM cost_components cc
                LEFT JOIN cost_values cv ON cv.component_id = cc.id
                    AND cv.year = %s AND cv.month = %s
                WHERE cc.level = 3
                    AND cc.parent_id = %s
                GROUP BY cc.id, cc.code, cc.name, cc.unit, cc.parent_id
                ORDER BY cc.name
            """
            cur.execute(query, [year, month, parent_component_id])
        else:
            return []
    elif department_id and has_children(department_id):
        child_departments = get_all_child_departments(department_id)
        if child_departments:
            placeholders = ','.join(['%s'] * len(child_departments))
            if parent_component_id:
                query = f"""
                    SELECT
                        cc.id,
                        cc.code,
                        cc.name,
                        cc.unit,
                        cc.parent_id,
                        COALESCE(SUM(cv.value), 0) as value
                    FROM cost_components cc
                    LEFT JOIN cost_values cv ON cv.component_id = cc.id
                        AND cv.year = %s AND cv.month = %s
                        AND cv.department_id IN ({placeholders})
                    WHERE cc.level = 3
                        AND cc.parent_id = %s
                    GROUP BY cc.id, cc.code, cc.name, cc.unit, cc.parent_id
                    ORDER BY cc.name
                """
                params = [year, month] + child_departments + [parent_component_id]
            else:
                return []
            cur.execute(query, params)
        else:
            cur.close()
            conn.close()
            return []
    else:
        if parent_component_id:
            query = """
                SELECT
                    cc.id,
                    cc.code,
                    cc.name,
                    cc.unit,
                    cc.parent_id,
                    COALESCE(SUM(cv.value), 0) as value
                FROM cost_components cc
                LEFT JOIN cost_values cv ON cv.component_id = cc.id
                    AND cv.year = %s AND cv.month = %s
                    AND cv.department_id = %s
                WHERE cc.level = 3
                    AND cc.parent_id = %s
                GROUP BY cc.id, cc.code, cc.name, cc.unit, cc.parent_id
                ORDER BY cc.name
            """
            cur.execute(query, [year, month, department_id, parent_component_id])
        else:
            return []

    result = cur.fetchall()
    cur.close()
    conn.close()
    return result


# ============================================================
# УДЕЛЬНЫЕ ЗАТРАТЫ ОТ ВЫРУЧКИ (УПЗ)
# ============================================================

def get_unit_cost_total(department_id=None, year=None, month=None):
    revenue = get_revenue_total(department_id, year, month)
    cost = get_cost_total(department_id, year, month)
    if revenue and revenue > 0:
        return round((cost / revenue) * 100, 2)
    return 0


def get_unit_cost_level1(department_id=None, year=None, month=None):
    costs = get_cost_level1(department_id, year, month)
    revenue = get_revenue_total(department_id, year, month)

    result = []
    for cost in costs:
        unit_cost = round((cost['value'] / revenue) * 100, 2) if revenue and revenue > 0 else 0
        result.append({
            'code': cost['code'],
            'name': cost['name'],
            'cost_value': cost['value'],
            'unit_cost_percent': unit_cost,
            'unit': '%'
        })
    return result


def get_unit_cost_level2(department_id=None, year=None, month=None, parent_code=None):
    """УПЗ для компонентов 2-го уровня — если parent_code указан, показываем только детей этого компонента"""
    costs = get_cost_level2(department_id, year, month, parent_code)
    revenue = get_revenue_total(department_id, year, month)

    result = []
    for cost in costs:
        unit_cost = round((cost['value'] / revenue) * 100, 2) if revenue and revenue > 0 else 0
        result.append({
            'code': cost['code'],
            'name': cost['name'],
            'cost_value': cost['value'],
            'unit_cost_percent': unit_cost,
            'unit': '%'
        })
    return result


def get_unit_cost_level3(department_id=None, year=None, month=None, parent_code=None):
    costs = get_cost_level3(department_id, year, month, parent_code)
    revenue = get_revenue_total(department_id, year, month)

    result = []
    for cost in costs:
        unit_cost = round((cost['value'] / revenue) * 100, 2) if revenue and revenue > 0 else 0
        result.append({
            'code': cost['code'],
            'name': cost['name'],
            'cost_value': cost['value'],
            'unit_cost_percent': unit_cost,
            'unit': '%'
        })
    return result


# ============================================================
# ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ДЛЯ ИЕРАРХИИ
# ============================================================

def has_children(department_id):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT EXISTS (SELECT 1 FROM departments WHERE parent_department_id = %s)", [department_id])
    result = cur.fetchone()['exists']
    cur.close()
    conn.close()
    return result


def get_all_child_departments(department_id):
    conn = get_db_connection()
    cur = conn.cursor()
    query = """
        WITH RECURSIVE dept_tree AS (
            SELECT id
            FROM departments
            WHERE parent_department_id = %s
            UNION ALL
            SELECT d.id
            FROM departments d
            JOIN dept_tree dt ON d.parent_department_id = dt.id
        )
        SELECT id FROM dept_tree
    """
    cur.execute(query, [department_id])
    result = cur.fetchall()
    cur.close()
    conn.close()
    return [row['id'] for row in result]


# ============================================================
# ФУНКЦИИ ДЛЯ РАЗВЕРТКИ (API)
# ============================================================

def get_revenue_level2_by_departments_aggregated(component_code, year=None, month=None):
    """Сумма детей уровня 2 по подразделениям"""
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT id FROM revenue_components WHERE code = %s", [component_code])
    parent = cur.fetchone()
    if not parent:
        cur.close()
        conn.close()
        return []
    parent_id = parent['id']
    query = """
        SELECT
            d.id as department_id,
            d.name as department_name,
            COALESCE(SUM(rv.value), 0) as value
        FROM revenue_values rv
        JOIN revenue_components rc ON rv.component_id = rc.id
        JOIN departments d ON rv.department_id = d.id
        WHERE rc.parent_id = %s
            AND rv.year = %s AND rv.month = %s
        GROUP BY d.id, d.name
        ORDER BY d.name
    """
    cur.execute(query, [parent_id, year, month])
    result = cur.fetchall()
    cur.close()
    conn.close()
    return result


def get_revenue_level2_by_departments(component_code, year=None, month=None):
    """Значения конечного компонента уровня 2 по подразделениям"""
    conn = get_db_connection()
    cur = conn.cursor()
    query = """
        SELECT
            d.id as department_id,
            d.name as department_name,
            rv.value,
            rc.unit
        FROM revenue_values rv
        JOIN revenue_components rc ON rv.component_id = rc.id
        JOIN departments d ON rv.department_id = d.id
        WHERE rc.code = %s
            AND rv.year = %s AND rv.month = %s
        ORDER BY d.name
    """
    cur.execute(query, [component_code, year, month])
    result = cur.fetchall()
    cur.close()
    conn.close()
    return result


def get_revenue_level3_by_departments(component_code, year=None, month=None):
    """Значения компонента уровня 3 по подразделениям"""
    conn = get_db_connection()
    cur = conn.cursor()
    query = """
        SELECT
            d.id as department_id,
            d.name as department_name,
            rv.value,
            rc.unit
        FROM revenue_values rv
        JOIN revenue_components rc ON rv.component_id = rc.id
        JOIN departments d ON rv.department_id = d.id
        WHERE rc.code = %s
            AND rv.year = %s AND rv.month = %s
        ORDER BY d.name
    """
    cur.execute(query, [component_code, year, month])
    result = cur.fetchall()
    cur.close()
    conn.close()
    return result


def get_cost_level2_by_departments_aggregated(component_code, year=None, month=None):
    """Сумма детей уровня 2 по подразделениям"""
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT id FROM cost_components WHERE code = %s", [component_code])
    parent = cur.fetchone()
    if not parent:
        cur.close()
        conn.close()
        return []
    parent_id = parent['id']
    query = """
        SELECT
            d.id as department_id,
            d.name as department_name,
            COALESCE(SUM(cv.value), 0) as value
        FROM cost_values cv
        JOIN cost_components cc ON cv.component_id = cc.id
        JOIN departments d ON cv.department_id = d.id
        WHERE cc.parent_id = %s
            AND cv.year = %s AND cv.month = %s
        GROUP BY d.id, d.name
        ORDER BY d.name
    """
    cur.execute(query, [parent_id, year, month])
    result = cur.fetchall()
    cur.close()
    conn.close()
    return result


def get_cost_level2_by_departments(component_code, year=None, month=None):
    """Значения конечного компонента уровня 2 по подразделениям"""
    conn = get_db_connection()
    cur = conn.cursor()
    query = """
        SELECT
            d.id as department_id,
            d.name as department_name,
            cv.value,
            cc.unit
        FROM cost_values cv
        JOIN cost_components cc ON cv.component_id = cc.id
        JOIN departments d ON cv.department_id = d.id
        WHERE cc.code = %s
            AND cv.year = %s AND cv.month = %s
        ORDER BY d.name
    """
    cur.execute(query, [component_code, year, month])
    result = cur.fetchall()
    cur.close()
    conn.close()
    return result


def get_cost_level3_by_departments(component_code, year=None, month=None):
    """Значения компонента уровня 3 по подразделениям"""
    conn = get_db_connection()
    cur = conn.cursor()
    query = """
        SELECT
            d.id as department_id,
            d.name as department_name,
            cv.value,
            cc.unit
        FROM cost_values cv
        JOIN cost_components cc ON cv.component_id = cc.id
        JOIN departments d ON cv.department_id = d.id
        WHERE cc.code = %s
            AND cv.year = %s AND cv.month = %s
        ORDER BY d.name
    """
    cur.execute(query, [component_code, year, month])
    result = cur.fetchall()
    cur.close()
    conn.close()
    return result


# ============================================================
# ПЛАНОВЫЕ ЗНАЧЕНИЯ
# ============================================================

def get_planned_revenue(department_id=None, year=None, month=None):
    """Получение плановой выручки"""
    conn = get_db_connection()
    cur = conn.cursor()

    # Для предприятия в целом (department_id = 1) суммируем все цеха
    if department_id == 1:
        child_departments = get_all_child_departments(department_id)
        if child_departments:
            placeholders = ','.join(['%s'] * len(child_departments))
            query = f"""
                SELECT COALESCE(SUM(planned_value), 0) as planned
                FROM planned_values
                WHERE indicator_type = 'revenue'
                    AND year = %s AND month = %s
                    AND department_id IN ({placeholders})
            """
            params = [year, month] + child_departments
            cur.execute(query, params)
        else:
            cur.close()
            conn.close()
            return 0
    elif department_id:
        query = """
            SELECT COALESCE(planned_value, 0) as planned
            FROM planned_values
            WHERE indicator_type = 'revenue'
                AND year = %s AND month = %s
                AND department_id = %s
        """
        cur.execute(query, [year, month, department_id])
    else:
        # Если department_id = None (только залогинились), суммируем все цеха
        query = """
            SELECT COALESCE(SUM(planned_value), 0) as planned
            FROM planned_values
            WHERE indicator_type = 'revenue'
                AND year = %s AND month = %s
        """
        cur.execute(query, [year, month])

    result = cur.fetchone()
    cur.close()
    conn.close()
    return result['planned'] if result else 0


def get_planned_cost(department_id=None, year=None, month=None):
    """Получение плановых затрат"""
    conn = get_db_connection()
    cur = conn.cursor()

    # Для предприятия в целом (department_id = 1) суммируем все цеха
    if department_id == 1:
        child_departments = get_all_child_departments(department_id)
        if child_departments:
            placeholders = ','.join(['%s'] * len(child_departments))
            query = f"""
                SELECT COALESCE(SUM(planned_value), 0) as planned
                FROM planned_values
                WHERE indicator_type = 'cost'
                    AND year = %s AND month = %s
                    AND department_id IN ({placeholders})
            """
            params = [year, month] + child_departments
            cur.execute(query, params)
        else:
            cur.close()
            conn.close()
            return 0
    elif department_id:
        query = """
            SELECT COALESCE(planned_value, 0) as planned
            FROM planned_values
            WHERE indicator_type = 'cost'
                AND year = %s AND month = %s
                AND department_id = %s
        """
        cur.execute(query, [year, month, department_id])
    else:
        # Если department_id = None (только залогинились), суммируем все цеха
        query = """
            SELECT COALESCE(SUM(planned_value), 0) as planned
            FROM planned_values
            WHERE indicator_type = 'cost'
                AND year = %s AND month = %s
        """
        cur.execute(query, [year, month])

    result = cur.fetchone()
    cur.close()
    conn.close()
    return result['planned'] if result else 0


def get_planned_deviation(fact, plan):
    """Расчет отклонения от плана"""
    if plan and plan > 0:
        deviation = fact - plan
        deviation_percent = round((deviation / plan) * 100, 2)
        return deviation, deviation_percent
    return 0, 0
