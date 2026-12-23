import os
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash, session, abort
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change-this-secret-before-production")

database_url = os.environ.get("DATABASE_URL", "sqlite:///learnhub.db")
if database_url.startswith("postgres://"):
    database_url = database_url.replace("postgres://", "postgresql://", 1)
app.config["SQLALCHEMY_DATABASE_URI"] = database_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)

class Course(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(180), nullable=False)
    description = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(80), default="General")
    lessons = db.relationship("Lesson", backref="course", cascade="all, delete-orphan", order_by="Lesson.position")
    quizzes = db.relationship("Quiz", backref="course", cascade="all, delete-orphan")

class Enrollment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    course_id = db.Column(db.Integer, db.ForeignKey("course.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    __table_args__ = (db.UniqueConstraint("user_id", "course_id"),)

class Lesson(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey("course.id"), nullable=False)
    title = db.Column(db.String(180), nullable=False)
    content = db.Column(db.Text, nullable=False)
    position = db.Column(db.Integer, default=1)

class LessonProgress(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    lesson_id = db.Column(db.Integer, db.ForeignKey("lesson.id"), nullable=False)
    completed_at = db.Column(db.DateTime, default=datetime.utcnow)
    __table_args__ = (db.UniqueConstraint("user_id", "lesson_id"),)

class Quiz(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey("course.id"), nullable=False)
    title = db.Column(db.String(180), nullable=False)
    questions = db.relationship("Question", backref="quiz", cascade="all, delete-orphan")

class Question(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    quiz_id = db.Column(db.Integer, db.ForeignKey("quiz.id"), nullable=False)
    prompt = db.Column(db.Text, nullable=False)
    option_a = db.Column(db.String(250), nullable=False)
    option_b = db.Column(db.String(250), nullable=False)
    option_c = db.Column(db.String(250), nullable=False)
    option_d = db.Column(db.String(250), nullable=False)
    correct = db.Column(db.String(1), nullable=False)

class QuizAttempt(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    quiz_id = db.Column(db.Integer, db.ForeignKey("quiz.id"), nullable=False)
    score = db.Column(db.Integer, nullable=False)
    total = db.Column(db.Integer, nullable=False)
    passed = db.Column(db.Boolean, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

def current_user():
    uid = session.get("user_id")
    return db.session.get(User, uid) if uid else None

@app.context_processor
def inject_user():
    return {"current_user": current_user()}

def admin_required():
    user = current_user()
    if not user or not user.is_admin:
        abort(403)

@app.route("/")
def index():
    courses = Course.query.order_by(Course.id.desc()).all()
    return render_template("index.html", courses=courses)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not name or not email or len(password) < 8:
            flash("Enter your name, a valid email, and a password with at least 8 characters.", "error")
        elif User.query.filter_by(email=email).first():
            flash("An account with that email already exists.", "error")
        else:
            user = User(name=name, email=email, password_hash=generate_password_hash(password))
            db.session.add(user)
            db.session.commit()
            session["user_id"] = user.id
            flash("Welcome to LearnHub!", "success")
            return redirect(url_for("dashboard"))
    return render_template("auth.html", mode="register")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password_hash, password):
            session["user_id"] = user.id
            return redirect(url_for("admin_dashboard" if user.is_admin else "dashboard"))
        flash("Incorrect email or password.", "error")
    return render_template("auth.html", mode="login")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

@app.route("/dashboard")
def dashboard():
    user = current_user()
    if not user:
        return redirect(url_for("login"))
    enrollments = Enrollment.query.filter_by(user_id=user.id).all()
    rows = []
    for enrollment in enrollments:
        course = db.session.get(Course, enrollment.course_id)
        total = Lesson.query.filter_by(course_id=course.id).count()
        done = (db.session.query(LessonProgress).join(Lesson).filter(
            LessonProgress.user_id == user.id, Lesson.course_id == course.id).count())
        rows.append({"course": course, "total": total, "done": done,
                     "percent": int(done * 100 / total) if total else 0})
    attempts = QuizAttempt.query.filter_by(user_id=user.id).order_by(QuizAttempt.created_at.desc()).limit(10).all()
    return render_template("dashboard.html", rows=rows, attempts=attempts)

@app.route("/course/<int:course_id>")
def course_detail(course_id):
    course = db.get_or_404(Course, course_id)
    user = current_user()
    enrolled = bool(user and Enrollment.query.filter_by(user_id=user.id, course_id=course.id).first())
    completed = set()
    if enrolled:
        completed = {p.lesson_id for p in LessonProgress.query.filter_by(user_id=user.id).all()}
    return render_template("course.html", course=course, enrolled=enrolled, completed=completed)

@app.route("/course/<int:course_id>/enroll", methods=["POST"])
def enroll(course_id):
    user = current_user()
    if not user:
        return redirect(url_for("login"))
    course = db.get_or_404(Course, course_id)
    if not Enrollment.query.filter_by(user_id=user.id, course_id=course.id).first():
        db.session.add(Enrollment(user_id=user.id, course_id=course.id))
        db.session.commit()
    return redirect(url_for("course_detail", course_id=course.id))

@app.route("/lesson/<int:lesson_id>", methods=["GET", "POST"])
def lesson_detail(lesson_id):
    user = current_user()
    if not user:
        return redirect(url_for("login"))
    lesson = db.get_or_404(Lesson, lesson_id)
    if not Enrollment.query.filter_by(user_id=user.id, course_id=lesson.course_id).first():
        abort(403)
    if request.method == "POST":
        if not LessonProgress.query.filter_by(user_id=user.id, lesson_id=lesson.id).first():
            db.session.add(LessonProgress(user_id=user.id, lesson_id=lesson.id))
            db.session.commit()
        return redirect(url_for("course_detail", course_id=lesson.course_id))
    return render_template("lesson.html", lesson=lesson)

@app.route("/quiz/<int:quiz_id>", methods=["GET", "POST"])
def take_quiz(quiz_id):
    user = current_user()
    if not user:
        return redirect(url_for("login"))
    quiz = db.get_or_404(Quiz, quiz_id)
    if not Enrollment.query.filter_by(user_id=user.id, course_id=quiz.course_id).first():
        abort(403)
    if request.method == "POST":
        questions = quiz.questions
        score = sum(1 for q in questions if request.form.get(str(q.id)) == q.correct)
        total = len(questions)
        passed = total > 0 and score / total >= 0.6
        db.session.add(QuizAttempt(user_id=user.id, quiz_id=quiz.id, score=score, total=total, passed=passed))
        db.session.commit()
        return render_template("quiz_result.html", quiz=quiz, score=score, total=total, passed=passed)
    return render_template("quiz.html", quiz=quiz)

@app.route("/certificate/<int:course_id>")
def certificate(course_id):
    user = current_user()
    if not user:
        return redirect(url_for("login"))
    course = db.get_or_404(Course, course_id)
    total = Lesson.query.filter_by(course_id=course.id).count()
    done = db.session.query(LessonProgress).join(Lesson).filter(
        LessonProgress.user_id == user.id, Lesson.course_id == course.id).count()
    passed = db.session.query(QuizAttempt).join(Quiz).filter(
        QuizAttempt.user_id == user.id, Quiz.course_id == course.id, QuizAttempt.passed.is_(True)).first()
    if total == 0 or done < total or not passed:
        flash("Complete every lesson and pass a quiz to unlock your certificate.", "error")
        return redirect(url_for("dashboard"))
    return render_template("certificate.html", user=user, course=course, date=datetime.utcnow().strftime("%d %B %Y"))

@app.route("/admin")
def admin_dashboard():
    admin_required()
    return render_template("admin.html", courses=Course.query.all(), users=User.query.count())

@app.route("/admin/course", methods=["POST"])
def add_course():
    admin_required()
    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    category = request.form.get("category", "General").strip()
    if title and description:
        db.session.add(Course(title=title, description=description, category=category))
        db.session.commit()
        flash("Course created.", "success")
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/course/<int:course_id>/lesson", methods=["POST"])
def add_lesson(course_id):
    admin_required()
    course = db.get_or_404(Course, course_id)
    title = request.form.get("title", "").strip()
    content = request.form.get("content", "").strip()
    if title and content:
        position = Lesson.query.filter_by(course_id=course.id).count() + 1
        db.session.add(Lesson(course_id=course.id, title=title, content=content, position=position))
        db.session.commit()
        flash("Lesson added.", "success")
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/course/<int:course_id>/quiz", methods=["POST"])
def add_quiz(course_id):
    admin_required()
    course = db.get_or_404(Course, course_id)
    title = request.form.get("title", "").strip()
    prompt = request.form.get("prompt", "").strip()
    options = [request.form.get(f"option_{x}", "").strip() for x in "abcd"]
    correct = request.form.get("correct", "").lower()
    if title and prompt and all(options) and correct in "abcd":
        quiz = Quiz(course_id=course.id, title=title)
        db.session.add(quiz)
        db.session.flush()
        db.session.add(Question(quiz_id=quiz.id, prompt=prompt, option_a=options[0],
                                option_b=options[1], option_c=options[2], option_d=options[3],
                                correct=correct))
        db.session.commit()
        flash("Quiz and question added.", "success")
    else:
        flash("Fill in every quiz field.", "error")
    return redirect(url_for("admin_dashboard"))

@app.errorhandler(403)
def forbidden(_):
    return render_template("message.html", title="Access denied", message="You don't have permission to view this page."), 403

@app.errorhandler(404)
def not_found(_):
    return render_template("message.html", title="Not found", message="The page you requested doesn't exist."), 404

def seed_data():
    if Course.query.count():
        return
    samples = [
        ("Python Programming for Beginners", "Learn Python fundamentals, variables, loops, functions and practical problem solving.", "Programming"),
        ("Full Stack Web Development", "Understand HTML, CSS, JavaScript, Flask routes and web application structure.", "Development"),
        ("Data Analytics with Python", "Explore data cleaning, analysis and visualization using Python tools.", "Data"),
        ("Machine Learning Fundamentals", "Learn supervised learning, model evaluation and core ML concepts.", "AI & ML"),
        ("SQL and Database Management", "Learn relational databases, SQL queries, joins and data modelling.", "Database"),
        ("Financial Accounting with Excel", "Practice accounting fundamentals, spreadsheets and financial reporting.", "Finance"),
    ]
    for title, desc, category in samples:
        course = Course(title=title, description=desc, category=category)
        db.session.add(course)
        db.session.flush()
        db.session.add(Lesson(course_id=course.id, title="Introduction", content=f"Welcome to {title}. This lesson introduces the course and its learning objectives.", position=1))
        db.session.add(Lesson(course_id=course.id, title="Core concepts", content="Review the key concepts, take notes, and practise the examples covered in this lesson.", position=2))
        quiz = Quiz(course_id=course.id, title="Course basics")
        db.session.add(quiz)
        db.session.flush()
        db.session.add(Question(quiz_id=quiz.id, prompt="What is the best way to learn a new topic?", option_a="Avoid practice", option_b="Study and practise regularly", option_c="Skip the basics", option_d="Memorize without understanding", correct="b"))
    admin_email = os.environ.get("ADMIN_EMAIL", "admin@learnhub.local").lower()
    admin_password = os.environ.get("ADMIN_PASSWORD", "ChangeMe123!")
    if not User.query.filter_by(email=admin_email).first():
        db.session.add(User(name="LearnHub Admin", email=admin_email,
                            password_hash=generate_password_hash(admin_password), is_admin=True))
    db.session.commit()

with app.app_context():
    db.create_all()
    seed_data()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
