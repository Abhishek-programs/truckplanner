# TruckPlanner Monorepo

## Description
Truck route planner and FMCSA-compliant log generator.

## Folders
- `backend/` → Django REST API
- `frontend/` → React web app

## Backend Setup
```bash
cd backend
python3 -m venv venv
source venv/bin/activate   # Activate venv for your system
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

---

## Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
