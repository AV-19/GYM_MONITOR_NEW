import os
import logging

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.middleware.cors import CORSMiddleware

from core import db, init_storage, logger
import routes_auth
import routes_app
import routes_cron
from seed import seed_demo

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")

app = FastAPI(title="GYM MONITOR API")

app.include_router(routes_auth.router)
app.include_router(routes_app.router)
app.include_router(routes_cron.router)

frontend_url = os.environ["FRONTEND_URL"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=[frontend_url, "http://localhost:3000"],
    allow_origin_regex=r"https://.*\.preview\.emergentagent\.com",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/")
async def root():
    return {"app": "GYM MONITOR", "status": "ok"}


@app.exception_handler(RequestValidationError)
async def validation_handler(request, exc):
    """Turn pydantic's raw validation output into one readable sentence."""
    labels = {"name": "Full name", "email": "Email", "phone": "Phone number",
              "password": "Password", "comment": "Comment", "title": "Title"}
    messages = []
    for err in exc.errors():
        field = next((str(p) for p in reversed(err.get("loc", [])) if p != "body"), "field")
        label = labels.get(field, field.replace("_", " ").capitalize())
        etype, msg = err.get("type", ""), err.get("msg", "is invalid")
        if etype == "missing":
            messages.append(f"{label} is required")
        elif "email" in etype or field == "email":
            messages.append("Please enter a valid email address, for example name@gmail.com")
        elif etype == "string_too_short":
            limit = (err.get("ctx") or {}).get("min_length")
            messages.append(f"{label} must be at least {limit} characters")
        else:
            messages.append(f"{label}: {msg}")
    return JSONResponse(status_code=422, content={"detail": " ".join(dict.fromkeys(messages))})


@app.on_event("startup")
async def startup():
    await db.users.create_index("email", unique=True)
    await db.users.create_index("user_id", unique=True)
    await db.sessions.create_index("session_token")
    await db.password_reset_tokens.create_index("expires_at", expireAfterSeconds=0)
    await db.login_attempts.create_index("identifier")
    await db.memberships.create_index([("gym_id", 1), ("user_id", 1)])
    await db.posts.create_index("gym_id")
    await db.notifications.create_index([("user_id", 1), ("is_read", 1)])
    try:
        init_storage()
        logger.info("Storage initialized")
    except Exception as e:
        logger.error(f"Storage init failed: {e}")
    await seed_demo()


@app.on_event("shutdown")
async def shutdown():
    pass
