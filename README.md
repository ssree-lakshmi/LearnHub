# LearnHub

A Flask-based online learning platform starter.

## Deploy on Render
1. Upload this project folder to a new GitHub repository.
2. In Render, choose **New → Web Service**, connect the repository, and use:
   - Build command: `pip install -r requirements.txt`
   - Start command: `gunicorn app:app`
3. Set environment variables:
   - `SECRET_KEY`: a long random secret
   - `ADMIN_EMAIL`: your chosen admin email
   - `ADMIN_PASSWORD`: a strong password (at least 8 characters)
4. For persistent production data, create a Render PostgreSQL database and set `DATABASE_URL` on the web service to its internal connection string.
5. Deploy. Your site will receive a `*.onrender.com` URL.

## Local run
```bash
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
py app.py
```
Open http://127.0.0.1:5000

## Important
The default admin credentials are only for local testing. Before deployment, set `ADMIN_EMAIL` and `ADMIN_PASSWORD` in Render. Do not share your admin password. If you use the default values, change them before exposing the site publicly.
