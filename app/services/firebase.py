import firebase_admin
from firebase_admin import credentials, storage, firestore
from app.core.config import settings

FIREBASE_BUCKET = settings.FIREBASE_BUCKET_NAME or ""
GOOGLE_CREDS = settings.GOOGLE_APPLICATION_CREDENTIALS or ""

if not FIREBASE_BUCKET or not GOOGLE_CREDS:
    raise RuntimeError("FIREBASE_BUCKET_NAME y GOOGLE_APPLICATION_CREDENTIALS deben estar configuradas.")

if not firebase_admin._apps:
    cred = credentials.Certificate(GOOGLE_CREDS)
    firebase_admin.initialize_app(cred, {"storageBucket": FIREBASE_BUCKET})

db = firestore.client()
bucket = storage.bucket()
