import sqlite3
from flask import Flask, render_template, request,redirect, session, g 
app = Flask(__name__) 
app.secret_key = "campusmate_secure_key" 
users=[] 
DATABASE = 'campusmate.db'

def get_db():
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE)
        # This allows us to access columns by name (like a dictionary)
        db.row_factory = sqlite3.Row
    return db

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()

def init_db():
    with app.app_context():
        db = get_db()
        db.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL
            )
        ''')
        db.execute('''
            CREATE TABLE IF NOT EXISTS attendance (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject TEXT NOT NULL,
                total INTEGER NOT NULL,
                attended INTEGER NOT NULL,
                percentage REAL NOT NULL
            )
        ''')
        db.execute('''
            CREATE TABLE IF NOT EXISTS assignments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject TEXT NOT NULL,
                task TEXT NOT NULL,
                due_date TEXT NOT NULL,
                status TEXT NOT NULL
            )
        ''')
        db.execute('''
            CREATE TABLE IF NOT EXISTS planner (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject TEXT NOT NULL,
                topic TEXT NOT NULL,
                days_left INTEGER NOT NULL,
                hours_needed INTEGER NOT NULL,
                priority_score REAL NOT NULL,
                status TEXT NOT NULL,
                color TEXT NOT NULL
            )
        ''')
        db.execute('''
            CREATE TABLE IF NOT EXISTS cgpa (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject TEXT NOT NULL,
                credits INTEGER NOT NULL,
                grade INTEGER NOT NULL
            )
        ''')
        db.execute('''
            CREATE TABLE IF NOT EXISTS notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject TEXT NOT NULL,
                topic TEXT NOT NULL,
                link TEXT NOT NULL
            )
        ''')
        db.execute('''
            CREATE TABLE IF NOT EXISTS timetable (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                day TEXT NOT NULL,
                time TEXT NOT NULL,
                subject TEXT NOT NULL,
                room TEXT NOT NULL
            )
        ''')
        db.execute('''
            CREATE TABLE IF NOT EXISTS syllabus (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject TEXT NOT NULL,
                module TEXT NOT NULL,
                status TEXT NOT NULL
            )
        ''')
        db.commit()


@app.route("/")
def home():
    if "user" not in session:
        return redirect("/login")
    
    db = get_db()
    attendance_rows = db.execute('SELECT * FROM attendance').fetchall()
    assignment_rows = db.execute('SELECT * FROM assignments').fetchall()
    cgpa_rows = db.execute('SELECT * FROM cgpa').fetchall()
    
    total_classes = sum(item['total'] for item in attendance_rows)
    attended_classes = sum(item['attended'] for item in attendance_rows)
    overall_attendance = round((attended_classes / total_classes) * 100, 2) if total_classes > 0 else 0.0
    
    pending_assignments = sum(1 for item in assignment_rows if item['status'] == 'Pending')
    
    total_credits = sum(item['credits'] for item in cgpa_rows)
    total_points = sum(item['credits'] * item['grade'] for item in cgpa_rows)
    overall_cgpa = round(total_points / total_credits, 2) if total_credits > 0 else 0.0

    stats = {
        "attendance": overall_attendance,
        "pending_assignments": pending_assignments,
        "cgpa": overall_cgpa
    }
    
    return render_template("index.html", username=session["user"], stats=stats)
    



@app.route("/logout")
def logout():
     session.pop("user",None)
     return redirect("/login")         
@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        action = request.form.get("action")
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        
        db = get_db() # Open database connection
        
        if action == "signup":
            if username and password:
                try:
                    # Insert new user into the database
                    db.execute('INSERT INTO users (username, password) VALUES (?, ?)', (username, password))
                    db.commit()
                    session["user"] = username
                    return redirect("/")
                except sqlite3.IntegrityError:
                    # SQLite automatically throws this error if the UNIQUE username already exists!
                    error = "Username already exists! Please log in."
                
        elif action == "login":
            # Check database for matching credentials
            user = db.execute('SELECT * FROM users WHERE username = ? AND password = ?', (username, password)).fetchone()
            if user:
                session["user"] = username
                return redirect("/")
            else:
                error = "Invalid username or password!"
                
    return render_template("login.html", error=error)


@app.route("/attendance", methods=["GET", "POST"])
def attendance():
    db = get_db()
    if request.method == "POST":
        subject = request.form.get("subject", "").strip()
        total_raw = request.form.get("total", "").strip()
        attended_raw = request.form.get("attended", "").strip()
        
        if subject and total_raw and attended_raw:
            total = int(total_raw)
            attended = int(attended_raw)
            
            if attended <= total and total > 0:
                percentage = round((attended / total) * 100, 2)
                existing = db.execute('SELECT * FROM attendance WHERE LOWER(subject) = ?', (subject.lower(),)).fetchone()
                
                if existing:
                    db.execute('UPDATE attendance SET total = ?, attended = ?, percentage = ? WHERE id = ?', 
                               (total, attended, percentage, existing['id']))
                else:
                    db.execute('INSERT INTO attendance (subject, total, attended, percentage) VALUES (?, ?, ?, ?)', 
                               (subject, total, attended, percentage))
                db.commit()
        return redirect("/attendance")
        
    records = db.execute('SELECT * FROM attendance').fetchall()
    return render_template("attendance.html", records=records)


@app.route("/assignment", methods=["GET", "POST"])
def assignment():
    db = get_db()
    if request.method == "POST":
        subject = request.form.get("subject", "").strip()
        task = request.form.get("task", "").strip()
        due_date = request.form.get("due_date", "").strip()
        status = request.form.get("status", "Pending").strip() # <-- Now it reads your input!
        
        if subject and task and due_date:
            existing = db.execute('SELECT * FROM assignments WHERE LOWER(subject) = ? AND LOWER(task) = ?', 
                                  (subject.lower(), task.lower())).fetchone()
            if existing:
                # If the task exists, it will now update the status too!
                db.execute('UPDATE assignments SET due_date = ?, status = ? WHERE id = ?', 
                           (due_date, status, existing['id']))
            else:
                # If it's a new task, it uses the status you typed in
                db.execute('INSERT INTO assignments (subject, task, due_date, status) VALUES (?, ?, ?, ?)', 
                           (subject, task, due_date, status))
            db.commit()
        return redirect("/assignment")
            
    records = db.execute('SELECT * FROM assignments').fetchall()
    return render_template("assignment.html", records=records)


@app.route("/planner", methods=["GET", "POST"])
def planner():
    db = get_db()
    if request.method == "POST":
        subject = request.form.get("subject", "").strip()
        topic = request.form.get("topic", "").strip()
        days_left = request.form.get("days_left", "").strip()
        hours_needed = request.form.get("hours_needed", "").strip()
        
        if subject and topic and days_left and hours_needed:
            d_left = int(days_left) if int(days_left) > 0 else 1
            h_needed = int(hours_needed)
            priority_score = round(h_needed / d_left, 2)
            
            if priority_score >= 2.0:
                status = "High Priority 🔥"
                color = "#e11d48"
            elif priority_score >= 1.0:
                status = "Medium Priority ⚡"
                color = "#ca8a04"
            else:
                status = "Low Priority ☕"
                color = "#16a34a"
                
            existing = db.execute('SELECT * FROM planner WHERE LOWER(subject) = ? AND LOWER(topic) = ?', 
                                  (subject.lower(), topic.lower())).fetchone()
            if existing:
                db.execute('UPDATE planner SET days_left = ?, hours_needed = ?, priority_score = ?, status = ?, color = ? WHERE id = ?',
                           (d_left, h_needed, priority_score, status, color, existing['id']))
            else:
                db.execute('INSERT INTO planner (subject, topic, days_left, hours_needed, priority_score, status, color) VALUES (?, ?, ?, ?, ?, ?, ?)',
                           (subject, topic, d_left, h_needed, priority_score, status, color))
            db.commit()
            
    records = db.execute('SELECT * FROM planner ORDER BY priority_score DESC').fetchall()
    return render_template("planner.html", records=records)

@app.route("/cgpa", methods=["GET", "POST"])
def cgpa():
    db = get_db()
    if request.method == "POST":
        subject = request.form.get("subject", "").strip()
        credits = request.form.get("credits", "").strip()
        grade = request.form.get("grade", "").strip()
        
        if subject and credits and grade:
            existing = db.execute('SELECT * FROM cgpa WHERE LOWER(subject) = ?', (subject.lower(),)).fetchone()
            if existing:
                db.execute('UPDATE cgpa SET credits = ?, grade = ? WHERE id = ?', (int(credits), int(grade), existing['id']))
            else:
                db.execute('INSERT INTO cgpa (subject, credits, grade) VALUES (?, ?, ?)', (subject, int(credits), int(grade)))
            db.commit()
            
    records = db.execute('SELECT * FROM cgpa').fetchall()
    total_credits = sum(item['credits'] for item in records)
    total_points = sum(item['credits'] * item['grade'] for item in records)
    current_cgpa = round(total_points / total_credits, 2) if total_credits > 0 else 0.0
            
    return render_template("cgpa.html", records=records, cgpa=current_cgpa)


@app.route("/notes", methods=["GET", "POST"])
def notes():
    db = get_db()
    if request.method == "POST":
        subject = request.form.get("subject", "").strip()
        topic = request.form.get("topic", "").strip()
        link = request.form.get("link", "").strip()
        
        if subject and topic and link:
            existing = db.execute('SELECT * FROM notes WHERE LOWER(subject) = ? AND LOWER(topic) = ?', (subject.lower(), topic.lower())).fetchone()
            if existing:
                db.execute('UPDATE notes SET link = ? WHERE id = ?', (link, existing['id']))
            else:
                db.execute('INSERT INTO notes (subject, topic, link) VALUES (?, ?, ?)', (subject, topic, link))
            db.commit()
                
    records = db.execute('SELECT * FROM notes').fetchall()
    return render_template("notes.html", records=records)


@app.route("/timetable", methods=["GET", "POST"])
def timetable():
    db = get_db()
    if request.method == "POST":
        day = request.form.get("day", "").strip()
        time = request.form.get("time", "").strip()
        subject = request.form.get("subject", "").strip()
        room = request.form.get("room", "").strip()
        
        if day and time and subject and room:
            existing = db.execute('SELECT * FROM timetable WHERE LOWER(day) = ? AND LOWER(time) = ?', (day.lower(), time.lower())).fetchone()
            if existing:
                db.execute('UPDATE timetable SET subject = ?, room = ? WHERE id = ?', (subject, room, existing['id']))
            else:
                db.execute('INSERT INTO timetable (day, time, subject, room) VALUES (?, ?, ?, ?)', (day, time, subject, room))
            db.commit()
                
    records = db.execute('SELECT * FROM timetable').fetchall()
    return render_template("timetable.html", records=records)


@app.route("/syllabus", methods=["GET", "POST"])
def syllabus():
    db = get_db()
    if request.method == "POST":
        subject = request.form.get("subject", "").strip()
        module = request.form.get("module", "").strip()
        status = request.form.get("status", "").strip()
        
        if subject and module and status:
            existing = db.execute('SELECT * FROM syllabus WHERE LOWER(subject) = ? AND LOWER(module) = ?', (subject.lower(), module.lower())).fetchone()
            if existing:
                db.execute('UPDATE syllabus SET status = ? WHERE id = ?', (status, existing['id']))
            else:
                db.execute('INSERT INTO syllabus (subject, module, status) VALUES (?, ?, ?)', (subject, module, status))
            db.commit()
            
    records = db.execute('SELECT * FROM syllabus').fetchall()
    return render_template("syllabus.html", records=records)

@app.route("/delete/<string:module>/<int:item_id>", methods=["POST"])
def delete_item(module, item_id):
    if "user" not in session:
        return redirect("/login")
        
    allowed_tables = ["attendance", "assignments", "planner", "cgpa", "notes", "timetable", "syllabus"]
    
    if module in allowed_tables:
        db = get_db()
        db.execute(f'DELETE FROM {module} WHERE id = ?', (item_id,))
        db.commit()
        
    return redirect(request.referrer or "/")

if __name__=="__main__":
     init_db()   
     app.run(debug=True)
