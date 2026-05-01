from flask import Flask, render_template, request, redirect, url_for, session, flash, send_file
from werkzeug.security import generate_password_hash, check_password_hash
from db import query, execute, get_db
import config
import pandas as pd
from datetime import datetime
import os

app = Flask(__name__)
app.config.from_object(config.Config)
app.secret_key = config.Config.key


# ====================== 公共函数 ======================
def get_all_departments():
    return query("SELECT id, name FROM departments ORDER BY id")

def send_text(getter_id, sender_id, send_text): #消息 审计
    execute("INSERT INTO messages (getter_id, sender_id, message_text) VALUES (%s, %s, %s)",
            (getter_id, sender_id, send_text))

    execute("INSERT INTO operation_logs (user_id, operation_text, operation_type) VALUES (%s, %s, %s)",
            (sender_id, f'发送通知: {send_text[:20]}...', 'message'))

def check_projects_days(): #临期 过期

    default_sender_id = 1

    #审批过期
    approval_days_gq = query("""
        SELECT p.id, p.title, p.proposer_id, p.department_id
        FROM projects p
        WHERE p.project_stage = '审批'
          AND TIMESTAMPDIFF(DAY, NOW(), DATE_ADD(p.create_time, INTERVAL 7 DAY)) <= 0
    """)

    for p in approval_days_gq:
        execute("UPDATE projects SET project_stage = '未审批', create_time = NOW() WHERE id = %s",
                (p['id'],))

        send_text(p['proposer_id'], default_sender_id,
                          f'您的项目【{p["title"]}】审批已过期，已退回（未审批），请重新申请审批')

        send_text(default_sender_id, default_sender_id,
                          f'项目【{p["title"]}】审批已过期')

        department_leaders = query("""
            SELECT id FROM users
            WHERE role = '部门负责人' AND department_id = %s
        """, (p['department_id'],))

        for leader in department_leaders:
            send_text(leader['id'], default_sender_id,
                              f'项目【{p["title"]}】审批已过期')

    #决策过期
    decision_days_gq = query("""
        SELECT p.id, p.title, p.proposer_id, p.department_id
        FROM projects p
        WHERE p.project_stage = '决策'
          AND TIMESTAMPDIFF(DAY, NOW(), DATE_ADD(p.create_time, INTERVAL 7 DAY)) <= 0
    """)

    for p in decision_days_gq:
        execute("UPDATE projects SET project_stage = '未决策', create_time = NOW() WHERE id = %s", (p['id'],))

        send_text(p['proposer_id'], default_sender_id,
                          f'您的项目【{p["title"]}】决策已过期，已退回审批阶段')

        send_text(default_sender_id, default_sender_id,
                          f'项目【{p["title"]}】决策已过期')

        department_leaders = query("""
            SELECT id FROM users WHERE role = '部门负责人' AND department_id = %s
        """,(p['department_id'],))

        for leader in department_leaders:
            send_text(leader['id'], default_sender_id,
                              f'项目【{p["title"]}】决策已过期，已退回给您，请重新申请决策')

        leaders = query("SELECT id FROM users WHERE role = '公司领导'")
        for leader in leaders:
            send_text(leader['id'], default_sender_id,
                              f'项目【{p["title"]}】决策已过期')

    #验收过期
    acceptance_days_gq = query("""
        SELECT p.id, p.title, p.proposer_id, p.department_id
        FROM projects p
        WHERE p.project_stage = '验收'
          AND TIMESTAMPDIFF(DAY, NOW(), DATE_ADD(p.create_time, INTERVAL 7 DAY)) <= 0
    """)

    for p in acceptance_days_gq:
        execute("UPDATE projects SET project_stage = '未验收', create_time = NOW() WHERE id = %s", (p['id'],))

        send_text(p['proposer_id'], default_sender_id,
                          f'您的项目【{p["title"]}】验收已过期，已退回')

        send_text(default_sender_id, default_sender_id,
                          f'项目【{p["title"]}】验收已过期')

        department_leaders = query("SELECT id FROM users WHERE role = '部门负责人' AND department_id = %s",
                             (p['department_id'],))
        for leader in department_leaders:
            send_text(leader['id'], default_sender_id,
                              f'项目【{p["title"]}】验收已过期')

    # 临期提醒 1-2 3-4

    # 审批提醒
    approval_warning = query("""
        SELECT p.title, p.department_id,
               TIMESTAMPDIFF(DAY, NOW(), DATE_ADD(p.create_time, INTERVAL 7 DAY)) as remaining_days
        FROM projects p WHERE p.project_stage = '审批'
    """)
    for r in approval_warning:
        if r.get('remaining_days') not in (1,2,3,4):
            continue
        department_leaders = query("SELECT id FROM users WHERE role = '部门负责人' AND department_id = %s",
                             (r['department_id'],))
        for leader in department_leaders:
            if r['remaining_days'] in (1, 2):
                send_text(leader['id'], default_sender_id,
                                  f'⚠️ 您的项目【{r["title"]}】还有 {r["remaining_days"]} 天到期，请抓紧审批！')
            elif r['remaining_days'] in (3, 4):
                send_text(leader['id'], default_sender_id,
                                  f'您的项目【{r["title"]}】还有 {r["remaining_days"]} 天到期，请及时审批！')

    # 决策提醒
    decision_warning = query("""
        SELECT p.title,
               TIMESTAMPDIFF(DAY, NOW(), DATE_ADD(p.create_time, INTERVAL 7 DAY)) as remaining_days
        FROM projects p WHERE p.project_stage = '决策'
    """)
    for r in decision_warning:
        leaders = query("SELECT id FROM users WHERE role = '公司领导'")
        for leader in leaders:
            if r['remaining_days'] in (1, 2):
                send_text(leader['id'], default_sender_id,
                                  f'⚠️ 您的项目【{r["title"]}】还有 {r["remaining_days"]} 天到期，请抓紧决策！')
            elif r['remaining_days'] in (3,4):
                send_text(leader['id'], default_sender_id,
                                  f'您的项目【{r["title"]}】还有 {r["remaining_days"]} 天到期，请及时决策！')

    # 验收提醒
    acceptance_warning = query("""
        SELECT p.title, p.department_id,
               TIMESTAMPDIFF(DAY, NOW(), DATE_ADD(p.create_time, INTERVAL 7 DAY)) as remaining_days
        FROM projects p WHERE p.project_stage = '验收'
    """)
    for r in acceptance_warning:
        if r.get('remaining_days') not in (1,2,3,4):
            continue
        department_leaders = query("SELECT id FROM users WHERE role = '部门负责人' AND department_id = %s",
                             (r['department_id'],))
        for leader in department_leaders:
            if r['remaining_days'] in (1, 2):
                send_text(leader['id'], default_sender_id,
                                  f'⚠️ 您的项目【{r["title"]}】还有 {r["remaining_days"]} 天到期，请抓紧验收！')

            elif r['remaining_days'] in (3, 4):
                send_text(leader['id'], default_sender_id,
                                  f'您的项目【{r["title"]}】还有 {r["remaining_days"]} 天到期，请及时验收！')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = query("SELECT * FROM users WHERE username = %s", (username,), one=True)
        if user and check_password_hash(user['password'], password):
            session['user_id'] = user['id']
            session['role'] = user['role']
            session['username'] = user['username']
            flash('登录成功！')
            return redirect(url_for('index'))
        else:
            flash('用户名或密码错误')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('已退出登录')
    return redirect(url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if session.get('role') != '管理员':
        flash('仅管理员可注册新用户')
        return redirect(url_for('index'))

    departments = get_all_departments()

    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password']
        role = request.form['role']
        department_id = int(request.form.get('department_id'))

        register_name = query("SELECT id FROM users WHERE username = %s", (username,), one=True)
        if register_name:
            flash('用户名已存在，请换一个用户名')
            return render_template('register.html', departments=departments)

        try:
            hashed_pw = generate_password_hash(password)
            execute("""
                INSERT INTO users (username, password, role, department_id, status)
                VALUES (%s, %s, %s, %s, '正常')
            """, (username, hashed_pw, role, department_id))

            do_register_user_name = session.get('username', '系统')
            execute("INSERT INTO operation_logs (user_id, operation_text, operation_type) VALUES (%s, %s, %s)",
                    (session['user_id'], f'{do_register_user_name}注册新用户{username}', 'user'))

            flash(f'注册成功！用户 【{username}】 已添加')
            return redirect(url_for('user_manage'))
        except Exception as e:
            flash(f'注册失败：{str(e)}')
            return render_template('register.html', departments=departments)

    return render_template('register.html', departments=departments)

#首页
@app.route('/')
def index():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    #登录时看有没有临期过期项目
    check_projects_days()

    user_id = session['user_id']
    role = session.get('role')
    username = session.get('username')

    #用户部门名称
    department_name = query("""
        SELECT d.name as department_name
        FROM users u
        LEFT JOIN departments d ON u.department_id = d.id
        WHERE u.id = %s
    """, (user_id,), one=True)

    current_department_name = department_name['department_name'] if department_name and department_name['department_name'] else '未设置'

    return render_template('index.html',
                           username=username,
                           role=role,
                           current_department_name=current_department_name)

#项目看板
@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    page = request.args.get('page', 1, type=int)
    page_number = 9

    #计算多少页
    total = query("SELECT COUNT(*) as cnt FROM projects WHERE project_stage = '完成'", one=True)['cnt']
    total_pages = (total + page_number - 1) // page_number

    projects = query("""
        SELECT p.id, p.title, p.project_stage, p.create_time,
               u.username as proposer_name,
               d.name as department_name
        FROM projects p
        LEFT JOIN users u ON p.proposer_id = u.id
        LEFT JOIN departments d ON u.department_id = d.id     
        WHERE p.project_stage = '完成'
        ORDER BY p.create_time DESC
        LIMIT %s OFFSET %s
    """, (page_number, (page - 1) * page_number))

    return render_template('dashboard.html',
                           projects=projects,
                           page=page,
                           total_pages=total_pages,
                           page_number=page_number)

#用户管理
@app.route('/user_manage')
def user_manage():
    if session.get('role') != '管理员':
        flash('无权限')
        return redirect(url_for('index'))
    search = request.args.get('search', '').strip()
    sql = "SELECT u.id, u.username, u.role, u.department_id, u.status, d.name as department_name FROM users u LEFT JOIN departments d ON u.department_id = d.id"
    params = []
    if search:
        sql += " WHERE u.username LIKE %s OR u.role LIKE %s"
        params = [f'%{search}%', f'%{search}%']
    users = query(sql, params) if params else query(sql)
    departments = get_all_departments()
    return render_template('user_manage.html', users=users, departments=departments, search=search)

#用户修改
@app.route('/many_update_users', methods=['POST'])
def many_update_users():
    if session.get('role') != '管理员':
        flash('无权限')
        return redirect(url_for('index'))

    do_update_user_name = session.get('username', '未知用户')
    updated_count = 0

    for key, new_value in request.form.items():
        if key.startswith('status_'):
            user_id = int(key.split('_')[1])
            old = query("SELECT status, username, role FROM users WHERE id = %s", (user_id,), one=True)
            if old and old['status'] != new_value:
                execute("UPDATE users SET status = %s WHERE id = %s", (new_value, user_id))
                update_text = f"{do_update_user_name}修改用户{old['username']}状态由{old['status']}到{new_value}"
                execute("INSERT INTO operation_logs (user_id, operation_text, operation_type) VALUES (%s, %s, %s)",
                        (session['user_id'], update_text, 'user'))
                updated_count += 1

        elif key.startswith('department_'):
            user_id = int(key.split('_')[1])
            old = query(
                "SELECT u.username, d.name as old_department_name FROM users u LEFT JOIN departments d ON u.department_id = d.id WHERE u.id = %s",
                (user_id,), one=True)
            new_department_name = query("SELECT name FROM departments WHERE id = %s", (new_value,), one=True)
            new_department_name = new_department_name['name'] if new_department_name else '未知部门'
            if old and str(old.get('old_department_name')) != new_department_name:
                execute("UPDATE users SET department_id = %s WHERE id = %s", (new_value, user_id))
                update_text = f"{do_update_user_name}修改用户{old['username']}所属部门由{old['old_department_name']}到{new_department_name}"
                execute("INSERT INTO operation_logs (user_id, operation_text, operation_type) VALUES (%s, %s, %s)",
                        (session['user_id'], update_text, 'user'))
                updated_count += 1

        elif key.startswith('role_'):
            user_id = int(key.split('_')[1])
            old = query("SELECT role, username FROM users WHERE id = %s", (user_id,), one=True)
            if old and old['role'] == '管理员':
                continue
            if new_value == '管理员':
                flash('管理员不能将他人设置为管理员')
                continue
            if old and old['role'] != new_value:
                execute("UPDATE users SET role = %s WHERE id = %s", (new_value, user_id))
                update_text = f"{do_update_user_name}修改用户{old['username']}权限为{new_value}"
                execute("INSERT INTO operation_logs (user_id, operation_text, operation_type) VALUES (%s, %s, %s)",
                        (session['user_id'], update_text, 'user'))
                updated_count += 1

    flash(f'修改成功！共更新 {updated_count} 条记录' if updated_count > 0 else '没有检测到实际修改')
    return redirect(url_for('user_manage'))

@app.route('/delete_user/<int:user_id>')
def delete_user(user_id):
    if session.get('role') != '管理员':
        flash('无权限')
        return redirect(url_for('index'))
    user = query("SELECT username FROM users WHERE id = %s", (user_id,), one=True)
    if user:
        do_delete_user_name = session.get('username', '系统')
        execute("INSERT INTO operation_logs (user_id, operation_text, operation_type) VALUES (%s, %s, %s)",
                (session['user_id'], f'{do_delete_user_name}注销用户{user["username"]}', 'user'))
    execute("DELETE FROM users WHERE id = %s", (user_id,))
    flash('用户已永久删除')
    return redirect(url_for('user_manage'))

@app.route('/add_department', methods=['POST'])
def add_department():
    if session.get('role') != '管理员':
        flash('无权限')
        return redirect(url_for('index'))
    department_name = request.form['department_name'].strip()
    if department_name:
        execute("INSERT INTO departments (name) VALUES (%s)", (department_name,))
        add_department_user_name = session.get('username', '系统')
        execute("INSERT INTO operation_logs (user_id, operation_text, operation_type) VALUES (%s, %s, %s)",
                (session['user_id'], f'{add_department_user_name}新增部门{department_name}', 'department'))
        flash(f'新部门【{department_name}】添加成功！')
    return redirect(url_for('user_manage'))

#项目申报
@app.route('/project_submit', methods=['GET', 'POST'])
def project_submit():
    if session.get('role') == '管理员':
        flash('管理员不能申报项目')
        return redirect(url_for('index'))

    departments = get_all_departments()

    if request.method == 'POST':
        title = request.form['title'].strip()
        project_text = request.form.get('project_text', '').strip()
        department_id = int(request.form.get('department_id'))

        if not title or not department_id:
            flash('项目标题和相关审批部门不能为空')
            return render_template('project_submit.html', departments=departments)

        execute("""
            INSERT INTO projects (title, project_text, proposer_id, department_id, project_stage)
            VALUES (%s, %s, %s, %s, '审批')
        """, (title, project_text, session['user_id'], department_id))

        department_leaders = query("""
            SELECT id FROM users 
            WHERE role = '部门负责人' AND department_id = %s
        """, (department_id,))
        for leader in department_leaders:
            if leader['id'] != session['user_id']:   # 关键排除
                send_text(leader['id'], session['user_id'], f'有新项目【{title}】需要您的审批')

        flash('项目申报成功！已自动进入审批阶段')
        return redirect(url_for('my_projects'))

    return render_template('project_submit.html', departments=departments)

#我的项目部分
@app.route('/my_projects')
def my_projects():
    if session.get('role') == '管理员':
        flash('管理员不能查看项目')
        return redirect(url_for('index'))

    user_id = session['user_id']

    projects = query("""
        SELECT id, title, project_stage, create_time, proposer_id
        FROM projects
        WHERE proposer_id = %s
          AND project_stage != '完成'          -- 只显示未完成项目
        ORDER BY create_time DESC
    """, (user_id,))

    return render_template('my_projects.html',
                           projects=projects,
                           current_user_id=user_id)

@app.route('/reapply_project/<int:project_id>', methods=['GET', 'POST'])
def reapply_project(project_id):
    #非驳回直接交
    if session.get('role') == '管理员':
        flash('无权限')
        return redirect(url_for('index'))

    project = query("SELECT * FROM projects WHERE id = %s AND proposer_id = %s",
                    (project_id, session['user_id']), one=True)
    if not project:
        flash('只能对自己的项目重新申请审批')
        return redirect(url_for('my_projects'))

    #GET显示表单
    if request.method == 'GET':
        if project['project_stage'] == '驳回':
            departments = get_all_departments()
            return render_template('reapply_project.html', project=project, departments=departments)
        else:
            #非驳回直接提交
            execute("""
                UPDATE projects
                SET project_stage  = '审批',
                    create_time    = NOW()
                WHERE id = %s
            """, (project_id,))
            flash('已重新提交审批！项目已进入待审批列表')

            department_leaders = query("SELECT id FROM users WHERE role = '部门负责人' AND department_id = %s",
                                 (project.get('department_id'),))
            for leader in department_leaders:
                if leader['id'] != session['user_id']:
                    send_text(leader['id'], session['user_id'], f'有新项目【{project["title"]}】需要您的审批')

            return redirect(url_for('my_projects'))

    #POST处理驳回的重新提交表单
    if request.method == 'POST':
        title = request.form['title'].strip()
        reapply_project_text = request.form.get('reapply_project_text', '').strip()
        department_id = int(request.form.get('department_id'))

        if not title or not department_id:
            flash('项目标题和相关审批部门不能为空')
            departments = get_all_departments()
            return render_template('reapply_project.html', project=project, departments=departments)

        execute("""
            UPDATE projects
            SET title          = %s,
                project_text    = %s,
                department_id  = %s,
                project_stage  = '审批',
                create_time    = NOW()
            WHERE id = %s
        """, (title, reapply_project_text, department_id, project_id))

        flash('重新申请审批成功！项目已进入待审批列表（倒计时已重置）')

        department_leaders = query("SELECT id FROM users WHERE role = '部门负责人' AND department_id = %s",
                             (department_id,))
        for leader in department_leaders:
            if leader['id'] != session['user_id']:
                send_text(leader['id'], session['user_id'], f'有新项目【{title}】需要您的审批')

        return redirect(url_for('my_projects'))

#申请重新决策
@app.route('/reapply_decision/<int:project_id>')
def reapply_decision(project_id):
    if session.get('role') != '部门负责人':
        flash('无权限')
        return redirect(url_for('index'))

    project = query("SELECT * FROM projects WHERE id = %s", (project_id,), one=True)
    if not project or project['project_stage'] != '未决策':
        flash('只能对未决策的项目重新申请决策')
        return redirect(url_for('index'))

    execute("""
        UPDATE projects 
        SET project_stage = '决策', 
            create_time = NOW()
        WHERE id = %s
    """, (project_id,))

    flash('已重新提交决策！项目已进入待决策列表')

    leader = query("SELECT id FROM users WHERE role = '公司领导'")
    if leader:
        send_text(leader['id'], session['user_id'], f'有新项目【{project["title"]}】需要您的决策')

    if session.get('role') == '部门负责人':
        return redirect(url_for('view_projects'))   # 返回部门项目页面
    else:
        return redirect(url_for('my_projects'))

#申请重新验收
@app.route('/reapply_acceptance/<int:project_id>')
def reapply_acceptance(project_id):
    if session.get('role') == '管理员':
        flash('无权限')
        return redirect(url_for('index'))

    project = query("SELECT * FROM projects WHERE id = %s AND proposer_id = %s",
                    (project_id, session['user_id']), one=True)
    if not project or project['project_stage'] not in ['未验收', '验收不通过']:
        flash('只能对未验收或验收不通过的项目重新申请验收')
        return redirect(url_for('my_projects'))

    execute("""
        UPDATE projects
        SET project_stage = '验收',
            create_time   = NOW()
        WHERE id = %s
    """, (project_id,))

    flash('已重新提交验收！项目已进入待验收列表（倒计时已重置）')

    department_leaders = query("""
        SELECT id FROM users 
        WHERE role = '部门负责人' AND department_id = %s
    """, (project.get('department_id'),))
    for leader in department_leaders:
        if leader['id'] != session['user_id']:
            send_text(leader['id'], session['user_id'], f'有新项目【{project["title"]}】需要您的验收')

    return redirect(url_for('my_projects'))

#项目表（我 部门 公司）
@app.route('/view_projects')
def view_projects():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    role = session.get('role')
    user_id = session['user_id']

    if role == '普通员工':
        projects = query("""
            SELECT p.id, p.title, p.project_stage, p.create_time,
                   u.username as proposer_name,
                   d.name as department_name,
                   p.proposer_id
            FROM projects p
            LEFT JOIN users u ON p.proposer_id = u.id
            LEFT JOIN departments d ON u.department_id = d.id
            WHERE p.proposer_id = %s
              AND p.project_stage != '完成'
            ORDER BY p.create_time DESC
        """, (user_id,))
        page_title = "我的项目"

    elif role == '部门负责人':
        projects = query("""
            SELECT p.id, p.title, p.project_stage, p.create_time,
                   u.username as proposer_name,
                   d.name as department_name,
                   p.proposer_id
            FROM projects p
            LEFT JOIN users u ON p.proposer_id = u.id
            LEFT JOIN departments d ON u.department_id = d.id
            WHERE u.department_id = (SELECT department_id FROM users WHERE id = %s)
              AND p.project_stage != '完成'
            ORDER BY p.create_time DESC
        """, (user_id,))
        page_title = "部门项目"

    else:  # 公司领导或管理员
        projects = query("""
            SELECT p.id, p.title, p.project_stage, p.create_time,
                   u.username as proposer_name,
                   d.name as department_name,
                   p.proposer_id
            FROM projects p
            LEFT JOIN users u ON p.proposer_id = u.id
            LEFT JOIN departments d ON u.department_id = d.id
            WHERE p.project_stage != '完成'
            ORDER BY p.create_time DESC
        """)
        page_title = "公司项目"

    return render_template('view_projects.html',
                           projects=projects,
                           page_title=page_title,
                           current_user_id=user_id)

#阶段汇报
@app.route('/project_report/<int:project_id>', methods=['GET', 'POST'])
def project_report(project_id):
    if session.get('role') == '管理员':
        flash('管理员不能提交阶段汇报')
        return redirect(url_for('index'))

    project = query("SELECT * FROM projects WHERE id = %s AND proposer_id = %s AND project_stage = '立项'",
                    (project_id, session['user_id']), one=True)
    if not project:
        flash('只能对自己立项的项目提交阶段汇报')
        return redirect(url_for('my_projects'))

    if request.method == 'POST':
        report_text = request.form.get('report_text')
        if report_text:
            execute("""
                INSERT INTO project_reports (project_id, reporter_id, project_reports_text)
                VALUES (%s, %s, %s)
            """, (project_id, session['user_id'], report_text))
            flash('阶段汇报提交成功！')
            return redirect(url_for('my_projects'))
        else:
            flash('汇报内容不能为空')

    return render_template('project_report.html', project=project)

#验收申请
@app.route('/apply_for_acceptance/<int:project_id>')
def apply_for_acceptance(project_id):
    if session.get('role') == '管理员':
        flash('管理员不能申请验收')
        return redirect(url_for('index'))

    project = query("SELECT * FROM projects WHERE id = %s", (project_id,), one=True)
    if not project or project['proposer_id'] != session['user_id']:
        flash('只能对自己立项或验收不通过/未验收的项目申请验收')
        return redirect(url_for('my_projects'))

    if project['project_stage'] not in ['立项', '验收不通过', '未验收']:
        flash('只能对自己立项或验收不通过/未验收的项目申请验收')
        return redirect(url_for('my_projects'))

    execute("UPDATE projects SET project_stage = '验收' WHERE id = %s", (project_id,))

    department_leaders = query("""
        SELECT id FROM users 
        WHERE role = '部门负责人' AND department_id = %s
    """, (project['department_id'],))
    for leader in department_leaders:
        if leader['id'] != session['user_id']:
            send_text(leader['id'], session['user_id'], f'有新项目【{project["title"]}】需要您的验收')

    flash('验收申请已提交！')
    return redirect(url_for('my_projects'))

#审批
@app.route('/approval_list')
def approval_list():
    if session.get('role') != '部门负责人':
        flash('无权限')
        return redirect(url_for('index'))

    check_projects_days()

    projects = query("""
        SELECT p.id,
               p.title,
               p.project_text,
               p.create_time,
               u.username as proposer_name,
               d.name as department_name,
               TIMESTAMPDIFF(DAY, NOW(), DATE_ADD(p.create_time, INTERVAL 7 DAY)) as warning_days
        FROM projects p
        LEFT JOIN users u ON p.proposer_id = u.id
        LEFT JOIN departments d ON p.department_id = d.id     
        WHERE p.project_stage = '审批'
          AND p.department_id = (SELECT department_id FROM users WHERE id = %s)
          AND p.proposer_id != %s
        ORDER BY p.create_time DESC
    """, (session['user_id'], session['user_id']))

    return render_template('approval_list.html', projects=projects)

@app.route('/approval_project/<int:project_id>', methods=['GET', 'POST'])
def approval_project(project_id):
    if session.get('role') != '部门负责人':
        flash('无权限')
        return redirect(url_for('index'))

    project = query("""
        SELECT p.*, u.username as proposer_name, d.name as department_name
        FROM projects p
        LEFT JOIN users u ON p.proposer_id = u.id
        LEFT JOIN departments d ON p.department_id = d.id
        WHERE p.id = %s AND p.project_stage IN ('审批', '未审批')
    """, (project_id,), one=True)

    if not project:
        flash('项目不存在或状态不正确')
        return redirect(url_for('approval_list'))

    if project['proposer_id'] == session['user_id']:
        flash('⚠️ 不能审批自己申报的项目！')
        return redirect(url_for('approval_list'))

    if request.method == 'POST':
        result = request.form.get('result')
        approval_text = request.form.get('approval_text', '')

        if result == '同意':
            execute("""
                INSERT INTO approvals (project_id, approvaler_id, result, approval_text)
                VALUES (%s, %s, %s, %s)
            """, (project_id, session['user_id'], '同意', approval_text))

            execute("""
                UPDATE projects 
                SET project_stage = '决策', 
                    approvaler_id = %s,
                    create_time = NOW()
                WHERE id = %s
            """, (session['user_id'], project_id))

            leaders = query("SELECT id FROM users WHERE role = '公司领导' AND id != %s", (project['proposer_id'],))
            for leader in leaders:
                send_text(leader['id'], session['user_id'], f'有新项目【{project["title"]}】需要您的决策')

            send_text(project['proposer_id'], session['user_id'],
                             f'您的项目【{project["title"]}】审批已通过，进入决策阶段')
            flash('✅ 审批通过！历史记录已保存，项目进入决策阶段')

        else:
            execute("""
                INSERT INTO approvals (project_id, approvaler_id, result, approval_text)
                VALUES (%s, %s, %s, %s)
            """, (project_id, session['user_id'], '否决', approval_text))

            execute("UPDATE projects SET project_stage = '驳回' WHERE id = %s", (project_id,))
            send_text(project['proposer_id'], session['user_id'],
                             f'您的项目【{project["title"]}】审批被驳回')
            flash('❌ 已驳回！历史记录已保存')

        return redirect(url_for('approval_list'))

    return render_template('approval_project.html', project=project)

#决策
@app.route('/decision_list')
def decision_list():
    if session.get('role') != '公司领导':
        flash('无权限')
        return redirect(url_for('index'))

    check_projects_days()

    projects = query("""
        SELECT p.id, p.title, p.create_time,
               u.username as proposer_name,
               d.name as department_name,
               TIMESTAMPDIFF(DAY, NOW(), DATE_ADD(p.create_time, INTERVAL 7 DAY)) as warning_days
        FROM projects p
        LEFT JOIN users u ON p.proposer_id = u.id
        LEFT JOIN departments d ON u.department_id = d.id
        WHERE p.project_stage = '决策'
          AND p.proposer_id != %s        
        ORDER BY p.create_time DESC
    """, (session['user_id'],))

    return render_template('decision_list.html', projects=projects)

@app.route('/decision_project/<int:project_id>', methods=['GET', 'POST'])
def decision_project(project_id):
    if session.get('role') != '公司领导':
        flash('无权限')
        return redirect(url_for('index'))

    project = query("""
        SELECT p.*, u.username as proposer_name, d.name as department_name
        FROM projects p
        LEFT JOIN users u ON p.proposer_id = u.id
        LEFT JOIN departments d ON p.department_id = d.id
        WHERE p.id = %s AND p.project_stage IN ('决策', '未决策')
    """, (project_id,), one=True)

    if not project:
        flash('项目不存在或状态不正确')
        return redirect(url_for('decision_list'))

    if project['proposer_id'] == session['user_id']:
        flash('⚠️ 不能决策自己申报的项目！')
        return redirect(url_for('decision_list'))

    if request.method == 'POST':
        result = request.form.get('result')
        decision_text = request.form.get('decision_text', '')

        if result == '同意':
            execute("""
                INSERT INTO decisions (project_id, decisioner_id, result, decision_acceptances_text, da_type)
                VALUES (%s, %s, %s, %s, '决策')
            """, (project_id, session['user_id'], '同意', decision_text))

            execute("""
                UPDATE projects 
                SET project_stage = '立项', 
                    decisioner_id = %s,
                    create_time = NOW()
                WHERE id = %s
            """, (session['user_id'], project_id))

            send_text(project['proposer_id'], session['user_id'],
                             f'您的项目【{project["title"]}】决策已通过，进入立项阶段')
            flash('✅ 决策通过！历史记录已保存')
        else:
            execute("""
                INSERT INTO decisions (project_id, decisioner_id, result, decision_acceptances_text, da_type)
                VALUES (%s, %s, %s, %s, '决策')
            """, (project_id, session['user_id'], '否决', decision_text))

            execute("UPDATE projects SET project_stage = '驳回' WHERE id = %s", (project_id,))
            send_text(project['proposer_id'], session['user_id'],
                              f'您的项目【{project["title"]}】决策被驳回')
            flash('❌ 决策已否决！历史记录已保存')

        return redirect(url_for('decision_list'))

    return render_template('decision_project.html', project=project)

#项目历史
@app.route('/project_history/<int:project_id>')
def project_history(project_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))

    project = query(""" 
        SELECT p.*, 
               proposer.username as proposer_name
        FROM projects p
        LEFT JOIN users proposer ON p.proposer_id = proposer.id
        WHERE p.id = %s
    """, (project_id,), one=True)

    if not project:
        flash('项目不存在')
        return redirect(url_for('dashboard'))

    # 审批记录
    approvals = query("""
        SELECT a.*, approval.username as approvaler_name
        FROM approvals a
        LEFT JOIN users approval ON a.approvaler_id = approval.id
        WHERE a.project_id = %s 
        ORDER BY a.create_time ASC
    """, (project_id,))

    # 决策记录
    decisions = query("""
        SELECT d.*, decisioner.username as decisioner_name
        FROM decisions d
        LEFT JOIN users decisioner ON d.decisioner_id = decisioner.id
        WHERE d.project_id = %s AND d.da_type = '决策'
        ORDER BY d.create_time ASC
    """, (project_id,))

    # 验收记录
    acceptances = query("""
        SELECT d.*, acceptancer.username as acceptancer_name
        FROM decisions d
        LEFT JOIN users acceptancer ON d.decisioner_id = acceptancer.id
        WHERE d.project_id = %s AND d.da_type = '验收'
        ORDER BY d.create_time ASC
    """, (project_id,))

    # 阶段汇报
    reports = query("""
        SELECT r.*, reporter.username as reporter_name
        FROM project_reports r
        LEFT JOIN users reporter ON r.reporter_id = reporter.id
        WHERE r.project_id = %s 
        ORDER BY r.create_time ASC
    """, (project_id,))

    return render_template('project_history.html',
                           project=project,
                           approvals=approvals,
                           decisions=decisions,
                           acceptances=acceptances,
                           reports=reports)

#审计
@app.route('/operation_logs')
def operation_logs():
    if session.get('role') != '管理员':
        flash('无权限')
        return redirect(url_for('index'))

    page = request.args.get('page', 1, type=int)
    page_number = 15

    #所需页数
    total = query("SELECT COUNT(*) as cnt FROM operation_logs", one=True)['cnt']
    total_pages = (total + page_number - 1) // page_number

    #一页几个，多少页
    logs = query("""
        SELECT l.*, u.username as operator_name 
        FROM operation_logs l 
        LEFT JOIN users u ON l.user_id = u.id 
        ORDER BY l.create_time DESC
        LIMIT %s OFFSET %s
    """, (page_number, (page - 1) * page_number))

    return render_template('operation_logs.html',
                           logs=logs,
                           page=page,
                           total_pages=total_pages,
                           page_number=page_number)

#消息
@app.route('/messages')
def messages():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    user_id = session['user_id']
    page = request.args.get('page', 1, type=int)
    page_number = 15

    #所需页数
    total = query("SELECT COUNT(*) as cnt FROM messages WHERE getter_id = %s", (user_id,), one=True)['cnt']
    total_pages = (total + page_number - 1) // page_number

    messages = query("""
        SELECT m.*, u.username as sender_name
        FROM messages m
        LEFT JOIN users u ON m.sender_id = u.id
        WHERE m.getter_id = %s
        ORDER BY m.create_time DESC
        LIMIT %s OFFSET %s
    """, (user_id, page_number, (page - 1) * page_number))

    return render_template('messages.html',
                           messages=messages,
                           page=page,
                           total_pages=total_pages,
                           page_number=page_number)

#导出
@app.route('/export_projects')
def export_projects():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    role = session.get('role')
    user_id = session['user_id']

    if role in ['管理员', '公司领导']:
        sql = """
            SELECT id AS `项目ID`, title AS `项目名称`, project_text AS `项目描述`,
                   proposer_id AS `申报人ID`, project_stage AS `当前阶段`,
                   approvaler_id AS `审批人ID`, decisioner_id AS `决策人ID`,
                   create_time AS `创建时间`, update_time AS `更新时间`
            FROM projects
        """
        params = []
    elif role == '部门负责人':
        sql = """
              SELECT p.id          AS `项目ID`,p.title AS `项目名称`,p.project_text AS `项目描述`,
                     p.proposer_id AS `申报人ID`,p.project_stage AS `当前阶段`,
                     p.approvaler_id AS `审批人ID`,p.decisioner_id AS `决策人ID`,
                     p.create_time AS `创建时间`,p.update_time AS `更新时间`
              FROM projects p
            JOIN users u ON p.proposer_id = u.id
              WHERE u.department_id = (SELECT department_id FROM users WHERE id = %s)
        """
        params = [user_id]
    elif role == '普通员工':
        sql = """
            SELECT id AS `项目ID`, title AS `项目名称`, project_text AS `项目描述`,
                   proposer_id AS `申报人ID`, project_stage AS `当前阶段`,
                   approvaler_id AS `审批人ID`, decisioner_id AS `决策人ID`,
                   create_time AS `创建时间`, update_time AS `更新时间`
            FROM projects
            WHERE proposer_id = %s
        """
        params = [user_id]
    else:
        flash('无权限导出')
        return redirect(url_for('dashboard'))

    export_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), '导出文件')
    os.makedirs(export_dir, exist_ok=True)
    conn = get_db()
    pd_excel = pd.read_sql_query(sql, conn, params=params)
    conn.close()

    for col in ['创建时间', '更新时间']:
        if col in pd_excel.columns:
            pd_excel[col] = pd.to_datetime(pd_excel[col], errors='coerce').dt.strftime('%Y-%m-%d %H:%M:%S')

    filename = f'南国食品项目导出_{datetime.now().strftime("%Y%m%d_%H%M")}.xlsx'
    full_path = os.path.join(export_dir, filename)
    pd_excel.to_excel(full_path, index=False)
    flash(f'导出成功！文件已保存到：导出文件/{filename}')
    return send_file(full_path, as_attachment=True, download_name=filename)

#验收
@app.route('/acceptance_list')
def acceptance_list():
    if session.get('role') != '部门负责人':
        flash('无权限')
        return redirect(url_for('index'))

    check_projects_days()

    user_id = session['user_id']

    projects = query("""
        SELECT p.*, 
               u.username as proposer_name, 
               d.name as department_name,
               TIMESTAMPDIFF(DAY, NOW(), DATE_ADD(p.create_time, INTERVAL 7 DAY)) as remaining_days
        FROM projects p
        LEFT JOIN users u ON p.proposer_id = u.id
        LEFT JOIN departments d ON u.department_id = d.id     -- 修正：通过 users 关联部门
        WHERE p.project_stage = '验收'
          AND u.department_id = (SELECT department_id FROM users WHERE id = %s)
          AND p.proposer_id != %s
        ORDER BY p.create_time DESC
    """, (user_id, user_id))

    return render_template('acceptance_list.html', projects=projects)


@app.route('/acceptance_project/<int:project_id>', methods=['GET', 'POST'])
def acceptance_project(project_id):
    """部门负责人验收项目 + 记录历史（da_type = '验收'）"""
    if session.get('role') != '部门负责人':
        flash('无权限')
        return redirect(url_for('index'))

    project = query("""
        SELECT p.*, u.username as proposer_name, d.name as department_name
        FROM projects p
        LEFT JOIN users u ON p.proposer_id = u.id
        LEFT JOIN departments d ON p.department_id = d.id
        WHERE p.id = %s AND p.project_stage = '验收'
    """, (project_id,), one=True)

    if not project:
        flash('项目不存在或已验收')
        return redirect(url_for('acceptance_list'))

    reports = query("""
        SELECT r.*, reporter.username as reporter_name
        FROM project_reports r
        LEFT JOIN users reporter ON r.reporter_id = reporter.id
        WHERE r.project_id = %s
        ORDER BY r.id ASC
    """, (project_id,))

    if request.method == 'POST':
        result_form = request.form.get('result')
        acceptance_text = request.form.get('acceptance_text', '')

        db_result = '同意' if result_form == '通过' else '否决'

        # 插入验收记录（da_type = '验收'）
        execute("""
            INSERT INTO decisions (project_id, decisioner_id, result, decision_acceptances_text, da_type)
            VALUES (%s, %s, %s, %s, '验收')
        """, (project_id, session['user_id'], db_result, acceptance_text))

        if result_form == '通过':
            execute("UPDATE projects SET project_stage = '完成' WHERE id = %s", (project_id,))
            send_text(project['proposer_id'], session['user_id'],
                             f'您的项目【{project["title"]}】已验收通过！')
            flash('✅ 验收通过！历史记录已保存')
        else:
            execute("UPDATE projects SET project_stage = '验收不通过' WHERE id = %s", (project_id,))
            send_text(project['proposer_id'], session['user_id'],
                             f'您的项目【{project["title"]}】验收被打回')
            flash('❌ 已打回！历史记录已保存')

        return redirect(url_for('acceptance_list'))

    return render_template('acceptance_project.html', project=project, reports=reports)


if __name__ == '__main__':
    app.run(debug=True)