import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.main import app, Base, User, Resource, get_db, hasher

@pytest.fixture
def client():
    engine=create_engine('sqlite://',connect_args={'check_same_thread':False},poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session=sessionmaker(bind=engine)
    with Session() as db:
        db.add_all([Resource(title='Open',classification='public',content='open'),Resource(title='Secret',classification='secret',content='hidden')]); db.commit()
    def override():
        with Session() as db: yield db
    app.dependency_overrides[get_db]=override
    with TestClient(app) as c: yield c,Session
    app.dependency_overrides.clear(); engine.dispose()

def register(c): return c.post('/api/register',json={'login':'student','password':'Strong123!'})
def auth(c):
    register(c)
    return {'Authorization':'Bearer '+c.post('/api/login',json={'login':'student','password':'Strong123!'}).json()['token']}
def test_registration(client):
    c,S=client; assert register(c).status_code==201
    with S() as db:
        u=db.scalar(select(User)); assert u.password_hash.startswith('$argon2id$'); assert hasher.verify(u.password_hash,'Strong123!'); assert u.clearance=='public'
def test_duplicate(client):
    c,_=client; register(c); assert register(c).status_code==409
def test_weak_password(client):
    c,_=client; r=c.post('/api/register',json={'login':'student','password':'weak'}); assert r.status_code==422; assert 'weak' not in r.text

def test_allowed(client):
    c,_=client; assert c.get('/api/resources/1',headers=auth(c)).json()['content']=='open'
def test_denied(client):
    c,_=client; h=auth(c); r=c.get('/api/resources/2',headers=h); assert r.status_code==403; assert 'hidden' not in r.text; assert 'content' not in c.get('/api/resources',headers=h).json()[1]
def test_no_token(client):
    c,_=client; assert c.get('/api/resources/1').status_code==401
