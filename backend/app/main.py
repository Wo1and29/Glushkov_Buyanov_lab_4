import os, re, json, logging
from datetime import datetime, timezone
from fastapi import FastAPI, Depends, HTTPException, Request, Header
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, field_validator
from sqlalchemy import create_engine, String, DateTime, Text, select, CheckConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker, Session
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from argon2 import PasswordHasher, Type
from argon2.exceptions import VerifyMismatchError, VerificationError
from itsdangerous import URLSafeTimedSerializer, BadSignature

logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger('lab4')
def log(event, error=False, **fields):
    level = 'ERROR' if error else 'INFO'
    logger.log(logging.ERROR if error else logging.INFO, json.dumps({'level':level,'event':event, **fields}, ensure_ascii=False))

LEVELS = {'public':0, 'internal':1, 'confidential':2, 'secret':3}
engine = create_engine(os.getenv('DATABASE_URL','sqlite:///./local.db'), pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine)
if os.getenv('HASH_SCHEME','argon2id') != 'argon2id':
    raise RuntimeError('Only argon2id is supported')
hasher = PasswordHasher(time_cost=int(os.getenv('ARGON2_TIME_COST','3')), memory_cost=int(os.getenv('ARGON2_MEMORY_COST','65536')), parallelism=int(os.getenv('ARGON2_PARALLELISM','4')), type=Type.ID)
signer = URLSafeTimedSerializer(os.getenv('SECRET_KEY','local-test-key'), salt='lab4-session')
class Base(DeclarativeBase): pass
class User(Base):
    __tablename__ = 'users'
    id: Mapped[int] = mapped_column(primary_key=True)
    login: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    clearance: Mapped[str] = mapped_column(String(16), default='public', server_default='public')
    __table_args__ = (CheckConstraint("clearance in ('public','internal','confidential','secret')"),)
class Resource(Base):
    __tablename__ = 'resources'
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(100))
    classification: Mapped[str] = mapped_column(String(16))
    content: Mapped[str] = mapped_column(Text)
    __table_args__ = (CheckConstraint("classification in ('public','internal','confidential','secret')"),)

def get_db():
    with SessionLocal() as db: yield db
class Credentials(BaseModel):
    login: str
    password: str
class Registration(Credentials):
    @field_validator('login')
    @classmethod
    def valid_login(cls, v):
        if not re.fullmatch(r'[A-Za-z0-9._-]{3,32}', v): raise ValueError('Логин: 3–32 латинских символа, цифры, точка, _ или -')
        return v
    @field_validator('password')
    @classmethod
    def valid_password(cls,v):
        if not (8 <= len(v) <= 256 and re.search(r'[A-Z]',v) and re.search(r'[a-z]',v) and re.search(r'[0-9]',v) and re.search(r'[^A-Za-z0-9\s]',v)):
            raise ValueError('Пароль: 8–256 символов, заглавная и строчная буквы, цифра и спецсимвол')
        return v
app = FastAPI(title='Лабораторная работа 4 — MAC')
@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    log('validation_error', True, path=request.url.path)
    return JSONResponse(status_code=422, content={'detail':[{'field':str(e['loc'][-1]), 'message':e['msg'] if e['type']=='value_error' else 'Некорректное или отсутствующее поле'} for e in exc.errors()]})
@app.exception_handler(SQLAlchemyError)
async def db_error(request: Request, exc: SQLAlchemyError):
    log('database_error', True)
    return JSONResponse(status_code=500, content={'detail':'Ошибка базы данных'})
@app.post('/api/register', status_code=201)
def register(data: Registration, db: Session=Depends(get_db)):
    user=User(login=data.login,password_hash=hasher.hash(data.password),clearance='public')
    db.add(user)
    try: db.commit()
    except IntegrityError:
        db.rollback(); log('duplicate_login', True, login=data.login)
        raise HTTPException(409,'Логин уже занят')
    log('registration_success', login=data.login)
    return {'message':'user создан','clearance':user.clearance}
@app.post('/api/login')
def login(data: Credentials, db: Session=Depends(get_db)):
    user=db.scalar(select(User).where(User.login==data.login))
    try: valid=bool(user and hasher.verify(user.password_hash,data.password))
    except (VerifyMismatchError, VerificationError): valid=False
    if not valid: raise HTTPException(401,'Неверный логин или пароль')
    return {'token':signer.dumps(user.id),'login':user.login,'clearance':user.clearance}
def current_user(authorization: str=Header(default=''), db: Session=Depends(get_db)):
    try:
        if not authorization.startswith('Bearer '): raise BadSignature('missing')
        uid=signer.loads(authorization[7:],max_age=3600)
        user=db.get(User,uid)
        if user is None: raise BadSignature('missing user')
        return user
    except BadSignature: raise HTTPException(401,'Войдите в систему')
def allowed(user,resource): return LEVELS[user.clearance]>=LEVELS[resource.classification]
@app.get('/api/resources')
def resources(user: User=Depends(current_user), db: Session=Depends(get_db)):
    return [{'id':r.id,'title':r.title,'classification':r.classification,'allowed':allowed(user,r)} for r in db.scalars(select(Resource).order_by(Resource.id))]
@app.get('/api/resources/{resource_id}')
def resource(resource_id:int, user: User=Depends(current_user), db:Session=Depends(get_db)):
    r=db.get(Resource,resource_id)
    if r is None: raise HTTPException(404,'Ресурс не найден')
    if not allowed(user,r):
        log('access_denied', resource_id=resource_id,user_id=user.id)
        raise HTTPException(403,'Недостаточный уровень допуска')
    log('access_granted', resource_id=resource_id,user_id=user.id)
    return {'id':r.id,'title':r.title,'content':r.content,'classification':r.classification}
