from fastapi import FastAPI, Request, Depends
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware
from sqlalchemy.orm import Session
from . import models
from .database import engine, get_db
from .config import settings
import requests   # <-- ADDED

# --- FastAPI App ---
app = FastAPI()
app.add_middleware(
    SessionMiddleware,
    secret_key=settings.secret_key
)


origins = ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static files + templates
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# --- Helpers ---
def get_total_dogs_and_last(db: Session):
    row = db.query(models.DogRound).filter(models.DogRound.id == 1).first()
    if row:
        return row.total_dogs, row.last_dog
    return 0, None

def get_user_from_database(db: Session, user_name: str):
    return db.query(models.User).filter(models.User.user_name == user_name).first()

def create_or_update_user(db: Session, user_name: str):
    user = get_user_from_database(db, user_name)

    if user:
        user.logins += 1
    else:
        user = models.User(user_name=user_name, logins=1, total_dogs=0)
        db.add(user)

    db.commit()
    db.refresh(user)
    return user

def get_leaderboard(db: Session):
    return db.query(models.User).order_by(models.User.total_dogs.desc()).all()

def trophy_or_position(index: int):
    if index == 0:
        return "🏆"
    return index + 1

# Register filter
templates.env.filters["trophy_or_position"] = trophy_or_position

@app.on_event("startup")
def startup_event():
    models.Base.metadata.create_all(bind=engine)

# --- Routes ---
@app.api_route("/", methods=['GET', 'POST'], response_class=HTMLResponse)
async def home(request: Request, db: Session = Depends(get_db)):
    user = None
    if request.method == 'POST':
        form = await request.form()
        user_name = (form.get("user_name") or "").strip()
        if user_name:
            request.session['user'] = user_name
            # <-- PASS db here
            user = create_or_update_user(db, user_name)

    # <-- PASS db here
    total_dogs, last_dog = get_total_dogs_and_last(db)

    return templates.TemplateResponse("dog.html", {
        "request": request,
        "session": request.session,
        "total_dogs": total_dogs,
        "dog_image": last_dog,
        "user": user,
        "users": list(enumerate(get_leaderboard(db)))   # <-- PASS db here
    })

@app.get("/get_dog", response_class=HTMLResponse)
def get_dog(request: Request, db: Session = Depends(get_db)):
    # Get a random dog image
    response = requests.get("https://dog.ceo/api/breeds/image/random")
    dog_image = response.json()["message"]

    # Update global dog round
    round_row = db.query(models.DogRound).filter(models.DogRound.id == 1).first()
    if not round_row:
        round_row = models.DogRound(id=1, total_dogs=0, last_dog=None)
        db.add(round_row)

    round_row.total_dogs += 1
    round_row.last_dog = dog_image
    db.commit()

    # Update logged-in user
    if request.session.get("user"):
        user = get_user_from_database(db, request.session["user"])
        if user:
            user.total_dogs += 1
            db.commit()
            db.refresh(user)
    else:
        user = None

    total_dogs, last_dog = get_total_dogs_and_last(db)

    return templates.TemplateResponse("dog.html", {
        "request": request,
        "session": request.session,
        "dog_image": last_dog,
        "user": user,
        "users": list(enumerate(get_leaderboard(db))),
        "total_dogs": total_dogs
    })

# <-- add db dependency here so helpers that need db can run
@app.get("/logout", response_class=HTMLResponse)
def logout(request: Request, db: Session = Depends(get_db)):
    request.session['user'] = None
    total_dogs, last_dog = get_total_dogs_and_last(db)
    return templates.TemplateResponse("dog.html", {
        "request": request,
        "session": request.session,
        "total_dogs": total_dogs,
        "dog_image": last_dog,
        "user": None,
        "users": list(enumerate(get_leaderboard(db)))
    })
